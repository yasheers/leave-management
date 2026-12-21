from datetime import date, timedelta

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import LeaveRequest, LeaveRequestEvent, User
from .services import create_leave_request

URL = "/api/leave-requests"
THIS_YEAR = timezone.localdate().year

# A Monday in mid-January next year: always in the future and never near a year boundary.
_mid_january = date(THIS_YEAR + 1, 1, 10)
MONDAY = _mid_january + timedelta(days=-_mid_january.weekday() % 7)
WEDNESDAY = MONDAY + timedelta(days=2)
SATURDAY = MONDAY + timedelta(days=5)
SUNDAY = MONDAY + timedelta(days=6)


class LeaveRequestTestCase(TestCase):
    """Shared users: one manager and two employees."""

    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_user(
            "manager@example.test", first_name="Mia", last_name="Manager", role=User.Role.MANAGER
        )
        cls.eve = User.objects.create_user(
            "eve@example.test", first_name="Eve", last_name="Employee", manager=cls.manager
        )
        cls.other = User.objects.create_user("other@example.test", manager=cls.manager)

    def setUp(self):
        self.client = APIClient()
        self.client.force_login(self.eve)

    def make_request(self, employee, start=MONDAY, end=WEDNESDAY, leave_type="ANNUAL"):
        return create_leave_request(
            employee, leave_type=leave_type, start_date=start, end_date=end
        )


class CreateRequestTests(LeaveRequestTestCase):
    def submit(self, **changes):
        data = {
            "leave_type": "ANNUAL",
            "start_date": MONDAY.isoformat(),
            "end_date": WEDNESDAY.isoformat(),
            "reason": "Family visit",
            **changes,
        }
        return self.client.post(URL, data, format="json")

    def assert_field_error(self, response, field):
        self.assertEqual(response.status_code, 400)
        self.assertEqual(list(response.json()), [field])
        self.assertEqual(LeaveRequest.objects.count(), 0)

    def test_create_saves_pending_request_and_event(self):
        response = self.submit()
        self.assertEqual(response.status_code, 201)

        saved = LeaveRequest.objects.get()
        self.assertEqual(response.json()["id"], saved.id)
        self.assertEqual(saved.employee, self.eve)
        self.assertEqual(saved.status, "PENDING")
        self.assertEqual(saved.working_days, 3)
        self.assertEqual(saved.reason, "Family visit")

        event = LeaveRequestEvent.objects.get()  # R13
        self.assertEqual(event.request, saved)
        self.assertEqual(event.actor, self.eve)
        self.assertEqual((event.from_status, event.to_status), ("", "PENDING"))

    def test_weekend_is_not_counted(self):
        next_monday = MONDAY + timedelta(days=7)
        self.assertEqual(self.submit(end_date=next_monday.isoformat()).json()["working_days"], 6)

    def test_server_controlled_fields_are_ignored(self):  # A6
        response = self.submit(
            working_days=1, status="APPROVED", employee=self.other.id, decision_comment="ok"
        )
        self.assertEqual(response.status_code, 201)
        saved = LeaveRequest.objects.get()
        self.assertEqual(saved.working_days, 3)
        self.assertEqual(saved.status, "PENDING")
        self.assertEqual(saved.employee, self.eve)
        self.assertEqual(saved.decision_comment, "")

    def test_end_before_start_is_rejected(self):  # R1
        response = self.submit(start_date=WEDNESDAY.isoformat(), end_date=MONDAY.isoformat())
        self.assert_field_error(response, "end_date")

    def test_weekend_only_is_rejected(self):  # R4
        response = self.submit(start_date=SATURDAY.isoformat(), end_date=SUNDAY.isoformat())
        self.assert_field_error(response, "end_date")

    def test_reason_limit(self):  # R7
        self.assert_field_error(self.submit(reason="x" * 501), "reason")
        self.assertEqual(self.submit(reason="x" * 500).status_code, 201)

    def test_reason_is_optional(self):  # R7
        self.assertEqual(self.submit(reason="").status_code, 201)

    def test_unknown_leave_type_is_rejected(self):
        self.assert_field_error(self.submit(leave_type="SICK"), "leave_type")

    def test_required_fields(self):
        response = self.client.post(URL, {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.json()), {"leave_type", "start_date", "end_date"})

    def test_manager_cannot_create(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.submit().status_code, 403)
        self.assertEqual(LeaveRequest.objects.count(), 0)


class ViewRequestTests(LeaveRequestTestCase):
    def test_list_shows_only_own_requests_newest_first(self):  # A2
        first = self.make_request(self.eve)
        week = timedelta(days=7)
        second = self.make_request(self.eve, start=MONDAY + week, end=WEDNESDAY + week)
        self.make_request(self.other)
        response = self.client.get(URL)
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.json()], [second.id, first.id])

    def test_detail_includes_history_and_decision_fields(self):
        leave_request = self.make_request(self.eve)
        leave_request.status = "APPROVED"
        leave_request.decided_by = self.manager
        leave_request.decided_at = timezone.now()
        leave_request.decision_comment = "Enjoy"
        leave_request.save()
        LeaveRequestEvent.objects.create(
            request=leave_request,
            actor=self.manager,
            from_status="PENDING",
            to_status="APPROVED",
            comment="Enjoy",
        )

        data = self.client.get(f"{URL}/{leave_request.id}").json()
        self.assertEqual(data["decided_by_name"], "Mia Manager")
        self.assertEqual(data["decision_comment"], "Enjoy")
        self.assertIsNotNone(data["decided_at"])
        self.assertEqual(
            [
                (e["actor_name"], e["from_status"], e["to_status"], e["comment"])
                for e in data["events"]
            ],
            [("Eve Employee", "", "PENDING", ""), ("Mia Manager", "PENDING", "APPROVED", "Enjoy")],
        )
        self.assertTrue(all(e["created_at"] for e in data["events"]))

    def test_other_employees_request_looks_like_a_missing_one(self):  # A4
        hidden = self.client.get(f"{URL}/{self.make_request(self.other).id}")
        missing = self.client.get(f"{URL}/999999")
        self.assertEqual(hidden.status_code, 404)
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(hidden.json(), missing.json())

    def test_signed_out_gets_403(self):  # A1
        leave_request = self.make_request(self.eve)
        self.client.logout()
        for path in (URL, f"{URL}/{leave_request.id}", "/api/me/balance"):
            self.assertEqual(self.client.get(path).status_code, 403, path)
        self.assertEqual(self.client.post(URL, {}, format="json").status_code, 403)


class BalanceTests(LeaveRequestTestCase):
    def add(self, status, days, employee=None, leave_type="ANNUAL", year=THIS_YEAR):
        LeaveRequest.objects.create(
            employee=employee or self.eve,
            leave_type=leave_type,
            start_date=date(year, 6, 1),
            end_date=date(year, 6, 30),
            working_days=days,
            status=status,
        )

    def test_no_requests(self):
        self.assertEqual(
            self.client.get("/api/me/balance").json(),
            {
                "year": THIS_YEAR,
                "allowance": 20,
                "approved_days": 0,
                "pending_days": 0,
                "remaining": 20,
            },
        )

    def test_counts_only_own_annual_leave_for_this_year(self):
        self.add("APPROVED", 5)
        self.add("PENDING", 3)
        # None of these should count:
        self.add("REJECTED", 1)
        self.add("CANCELLED", 1)
        self.add("APPROVED", 1, leave_type="UNPAID")
        self.add("APPROVED", 1, year=THIS_YEAR + 1)
        self.add("APPROVED", 1, employee=self.other)

        data = self.client.get("/api/me/balance").json()
        self.assertEqual(data["approved_days"], 5)
        self.assertEqual(data["pending_days"], 3)
        self.assertEqual(data["remaining"], 12)
