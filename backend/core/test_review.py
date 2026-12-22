from threading import Thread

from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase
from rest_framework.test import APIClient

from .models import LeaveRequest, LeaveRequestEvent, User
from .services import (
    RequestNotPending,
    cancel_leave_request,
    create_leave_request,
    decide_leave_request,
)
from .test_requests import MONDAY, WEDNESDAY

TEAM_URL = "/api/team/leave-requests"


def make_request(employee, leave_type="ANNUAL"):
    return create_leave_request(
        employee, leave_type=leave_type, start_date=MONDAY, end_date=WEDNESDAY  # 3 working days
    )


class ReviewTestCase(TestCase):
    """Same reporting lines as the demo data: Maya manages Alice and Ben, Omar manages Chloe."""

    @classmethod
    def setUpTestData(cls):
        def user(name, **extra):
            return User.objects.create_user(f"{name.lower()}@example.test", first_name=name, **extra)

        cls.maya = user("Maya", role=User.Role.MANAGER)
        cls.omar = user("Omar", role=User.Role.MANAGER)
        cls.alice = user("Alice", manager=cls.maya)
        cls.ben = user("Ben", manager=cls.maya)
        cls.chloe = user("Chloe", manager=cls.omar)
        cls.alice_request = make_request(cls.alice)
        cls.ben_request = make_request(cls.ben)
        cls.chloe_request = make_request(cls.chloe)

    def setUp(self):
        self.client = APIClient()
        self.client.force_login(self.maya)

    def url(self, leave_request, action=""):
        return f"/api/leave-requests/{leave_request.id}{action and '/' + action}"

    def decide(self, action, leave_request=None, **body):
        url = self.url(leave_request or self.alice_request, action)
        return self.client.post(url, body, format="json")

    def assert_still_pending(self, leave_request):
        leave_request.refresh_from_db()
        self.assertEqual(leave_request.status, "PENDING")
        self.assertEqual(leave_request.events.count(), 1)  # only the "submitted" event


class TeamListTests(ReviewTestCase):
    def ids(self, status):
        response = self.client.get(TEAM_URL, {"status": status})
        self.assertEqual(response.status_code, 200)
        return [row["id"] for row in response.json()]

    def test_pending_shows_direct_reports_only_oldest_first(self):  # A3
        self.assertEqual(self.ids("pending"), [self.alice_request.id, self.ben_request.id])
        row = self.client.get(TEAM_URL).json()[0]
        self.assertEqual(row["employee_name"], "Alice")
        self.assertEqual(row["employee_email"], "alice@example.test")

    def test_decided_shows_most_recently_updated_first(self):
        self.decide("approve", self.alice_request)
        self.decide("reject", self.ben_request, comment="Too busy")
        self.assertEqual(self.ids("decided"), [self.ben_request.id, self.alice_request.id])
        self.assertEqual(self.ids("pending"), [])

    def test_unknown_status_is_rejected(self):
        self.assertEqual(self.client.get(TEAM_URL, {"status": "other"}).status_code, 400)

    def test_employee_gets_403(self):  # A5
        self.client.force_login(self.alice)
        self.assertEqual(self.client.get(TEAM_URL).status_code, 403)

    def test_signed_out_gets_403(self):  # A1
        self.client.logout()
        self.assertEqual(self.client.get(TEAM_URL).status_code, 403)
        self.assertEqual(self.decide("approve").status_code, 403)


class ManagerDetailTests(ReviewTestCase):
    def test_manager_sees_employee_and_balance_for_the_leave_year(self):
        data = self.client.get(self.url(self.alice_request)).json()
        self.assertEqual(data["employee_name"], "Alice")
        self.assertEqual(
            data["employee_balance"],
            {
                "year": MONDAY.year,  # next year, not the current one
                "allowance": 20,
                "approved_days": 0,
                "pending_days": 3,
                "remaining": 17,
            },
        )

    def test_other_manager_gets_404(self):  # A4
        self.client.force_login(self.omar)
        self.assertEqual(self.client.get(self.url(self.alice_request)).status_code, 404)
        self.assertEqual(self.decide("approve").status_code, 404)
        self.assertEqual(self.decide("reject", comment="No").status_code, 404)
        self.assert_still_pending(self.alice_request)


class DecisionTests(ReviewTestCase):
    def test_approve_saves_decision_and_event(self):
        response = self.decide("approve")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "APPROVED")

        self.alice_request.refresh_from_db()
        self.assertEqual(self.alice_request.status, "APPROVED")
        self.assertEqual(self.alice_request.decided_by, self.maya)
        self.assertIsNotNone(self.alice_request.decided_at)

        event = self.alice_request.events.last()  # R13
        self.assertEqual((event.from_status, event.to_status), ("PENDING", "APPROVED"))
        self.assertEqual(event.actor, self.maya)

    def test_reject_stores_trimmed_comment(self):
        self.assertEqual(self.decide("reject", comment="  Too busy  ").status_code, 200)
        self.alice_request.refresh_from_db()
        self.assertEqual(self.alice_request.status, "REJECTED")
        self.assertEqual(self.alice_request.decision_comment, "Too busy")
        self.assertEqual(self.alice_request.events.last().comment, "Too busy")

    def test_reject_needs_a_comment(self):  # R11
        for body in ({}, {"comment": ""}, {"comment": "   "}, {"comment": "x" * 501}):
            response = self.decide("reject", **body)
            self.assertEqual(response.status_code, 400, body)
            self.assertIn("comment", response.json())
        self.assert_still_pending(self.alice_request)

    def test_approval_comment_limit(self):  # optional, but still max 500 characters
        response = self.decide("approve", comment="x" * 501)
        self.assertEqual(response.status_code, 400)
        self.assertIn("comment", response.json())
        self.assert_still_pending(self.alice_request)

    def test_cancelled_request_cannot_be_decided(self):  # R8
        LeaveRequest.objects.filter(pk=self.alice_request.pk).update(status="CANCELLED")
        for action, body in (("approve", {}), ("reject", {"comment": "No"})):
            response = self.decide(action, **body)
            self.assertEqual(response.status_code, 409, action)
            self.assertEqual(response.json(), {"detail": "This request has already been cancelled."})

    def test_employee_cannot_decide_own_request(self):  # A5
        self.client.force_login(self.alice)
        self.assertEqual(self.decide("approve").status_code, 403)
        self.assertEqual(self.decide("reject", comment="No").status_code, 403)
        self.assert_still_pending(self.alice_request)

    def test_employee_cannot_see_or_decide_a_colleagues_request(self):  # A4
        self.client.force_login(self.ben)
        self.assertEqual(self.decide("approve").status_code, 404)
        self.assert_still_pending(self.alice_request)

    def test_second_decision_gets_409(self):  # R8, R10
        self.decide("approve", comment="Enjoy")
        for response in (self.decide("approve"), self.decide("reject", comment="No")):
            self.assertEqual(response.status_code, 409)
            self.assertEqual(
                response.json(), {"detail": "This request has already been approved."}
            )
        self.alice_request.refresh_from_db()
        self.assertEqual(self.alice_request.status, "APPROVED")
        self.assertEqual(self.alice_request.decision_comment, "Enjoy")
        self.assertEqual(self.alice_request.events.count(), 2)

    def test_employee_sees_the_outcome(self):
        self.decide("reject", comment="Too busy")
        self.client.force_login(self.alice)
        data = self.client.get(self.url(self.alice_request)).json()
        self.assertEqual(data["status"], "REJECTED")
        self.assertEqual(data["decided_by_name"], "Maya")
        self.assertEqual(data["decision_comment"], "Too busy")
        self.assertEqual(data["events"][-1]["comment"], "Too busy")


class SimultaneousDecisionTests(TransactionTestCase):
    """Q14. TransactionTestCase really commits, so two connections can compete for one row."""

    def test_first_decision_wins(self):
        maya = User.objects.create_user("maya@example.test", role=User.Role.MANAGER)
        alice = User.objects.create_user("alice@example.test", manager=maya)
        leave_request = make_request(alice)
        outcomes = []

        def reject():  # runs in a second thread, which gets its own database connection
            try:
                decide_leave_request(
                    leave_request.id, manager=maya, new_status="REJECTED", comment="No"
                )
                outcomes.append("saved")
            except RequestNotPending:
                outcomes.append("conflict")
            finally:
                connection.close()

        second = Thread(target=reject)
        with transaction.atomic():
            decide_leave_request(
                leave_request.id, manager=maya, new_status="APPROVED", comment=""
            )
            second.start()
            second.join(timeout=0.5)
            self.assertTrue(second.is_alive())  # waiting for the row lock
        second.join(timeout=10)  # the approval is committed, so the second one can continue

        self.assertEqual(outcomes, ["conflict"])
        leave_request.refresh_from_db()
        self.assertEqual(leave_request.status, "APPROVED")
        self.assertEqual(LeaveRequestEvent.objects.filter(request=leave_request).count(), 2)

    def test_cancel_and_approve_at_once(self):
        maya = User.objects.create_user("maya2@example.test", role=User.Role.MANAGER)
        alice = User.objects.create_user("alice2@example.test", manager=maya)
        leave_request = make_request(alice)
        outcomes = []

        def cancel():  # the employee cancels while the manager's approval is being saved
            try:
                cancel_leave_request(leave_request.id, employee=alice)
                outcomes.append("saved")
            except RequestNotPending as error:
                outcomes.append(str(error.detail))
            finally:
                connection.close()

        second = Thread(target=cancel)
        with transaction.atomic():
            decide_leave_request(leave_request.id, manager=maya, new_status="APPROVED", comment="")
            second.start()
            second.join(timeout=0.5)
            self.assertTrue(second.is_alive())  # waiting for the row lock
        second.join(timeout=10)

        self.assertEqual(outcomes, ["This request has already been approved."])
        leave_request.refresh_from_db()
        self.assertEqual(leave_request.status, "APPROVED")
