"""Business rules R2, R3, R5, R6, R8, R9 and R12 (issue #9).

"Today" is fixed at Wednesday 12 June 2030, so date boundaries never depend on when tests run.
"""

from datetime import date, timedelta
from threading import Thread
from unittest.mock import patch

from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from .models import LeaveRequest, LeaveRequestEvent, User, count_working_days
from .services import create_leave_request

TODAY = date(2030, 6, 12)  # a Wednesday
MON = date(2030, 6, 17)  # the following Monday
_real_localdate = timezone.localdate


def fake_localdate(value=None, timezone=None):
    """timezone.localdate() returns TODAY; calls that convert a given value still work."""
    return TODAY if value is None else _real_localdate(value, timezone)


class RulesTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.maya = User.objects.create_user(
            "maya@example.test", first_name="Maya", last_name="Mbeki", role=User.Role.MANAGER
        )
        cls.eve = User.objects.create_user(
            "eve@example.test", first_name="Eve", last_name="Evans", manager=cls.maya
        )
        cls.other = User.objects.create_user("other@example.test", manager=cls.maya)

    def setUp(self):
        # Started here (not as a class decorator) so it also covers setUp and every subclass.
        patcher = patch("django.utils.timezone.localdate", new=fake_localdate)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.client = APIClient()
        self.client.force_login(self.eve)

    def submit(self, start, end, leave_type="ANNUAL"):
        body = {"leave_type": leave_type, "start_date": str(start), "end_date": str(end)}
        return self.client.post("/api/leave-requests", body, format="json")

    def existing(self, start, end, status, leave_type="ANNUAL", employee=None, days=None):
        """A request saved straight to the database, e.g. from earlier or entered by an admin."""
        return LeaveRequest.objects.create(
            employee=employee or self.eve,
            leave_type=leave_type,
            start_date=start,
            end_date=end,
            working_days=days if days is not None else count_working_days(start, end),
            status=status,
        )

    def use_up(self, days, status="APPROVED", year=2030):
        """Book `days` of annual leave in September, well away from the dates under test."""
        return self.existing(date(year, 9, 2), date(year, 9, 30), status, days=days)

    def assert_error(self, response, field, text=None):
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(list(response.json()), [field])
        if text:
            self.assertIn(text, response.json()[field][0])


class StartDateTests(RulesTestCase):  # R2
    def test_today_is_allowed(self):
        self.assertEqual(self.submit(TODAY, TODAY + timedelta(days=2)).status_code, 201)

    def test_yesterday_is_refused(self):
        response = self.submit(TODAY - timedelta(days=1), TODAY)
        self.assert_error(response, "start_date", "Start date can't be in the past.")


class SameYearTests(RulesTestCase):  # R3
    def test_new_year_crossing_is_refused(self):
        response = self.submit(date(2030, 12, 31), date(2031, 1, 1))
        self.assert_error(
            response,
            "end_date",
            "Requests can't span two calendar years — split it into two requests.",
        )

    def test_huge_range_gives_400_not_500(self):  # regression test for defect D5
        response = self.submit(MON, date(2230, 6, 17))
        self.assert_error(response, "end_date", "two calendar years")
        self.assertEqual(LeaveRequest.objects.count(), 0)

    def test_next_year_is_allowed(self):
        self.assertEqual(self.submit(date(2031, 1, 6), date(2031, 1, 8)).status_code, 201)


class OverlapTests(RulesTestCase):  # R5
    def setUp(self):
        super().setUp()
        self.existing(MON, MON + timedelta(days=2), "PENDING")  # Mon 17 – Wed 19 June

    def test_sharing_one_day_is_an_overlap(self):
        response = self.submit(MON + timedelta(days=2), MON + timedelta(days=4))
        self.assert_error(
            response,
            "start_date",
            "These dates overlap your pending request for 17 Jun 2030 – 19 Jun 2030.",
        )

    def test_starting_the_next_day_is_fine(self):
        self.assertEqual(self.submit(MON + timedelta(days=3), MON + timedelta(days=4)).status_code, 201)

    def test_surrounding_an_existing_request_is_an_overlap(self):
        self.assert_error(self.submit(MON - timedelta(days=3), MON + timedelta(days=7)), "start_date")

    def test_approved_requests_block_too(self):
        self.existing(MON + timedelta(days=7), MON + timedelta(days=7), "APPROVED")
        response = self.submit(MON + timedelta(days=7), MON + timedelta(days=8))
        self.assert_error(response, "start_date", "your approved request for 24 Jun 2030.")

    def test_rejected_and_cancelled_requests_do_not_block(self):
        week = timedelta(days=7)
        self.existing(MON + week, MON + week, "REJECTED")
        self.existing(MON + week, MON + week, "CANCELLED")
        self.assertEqual(self.submit(MON + week, MON + week).status_code, 201)

    def test_other_peoples_requests_do_not_block(self):
        LeaveRequest.objects.update(employee=self.other)
        self.assertEqual(self.submit(MON, MON).status_code, 201)

    def test_unpaid_leave_cannot_overlap_either(self):
        self.assert_error(self.submit(MON, MON, leave_type="UNPAID"), "start_date")


class AllowanceTests(RulesTestCase):  # R6
    def test_using_exactly_the_last_days_is_allowed(self):
        self.use_up(15)
        self.assertEqual(self.submit(MON, MON + timedelta(days=4)).status_code, 201)  # 5 days
        balance = self.client.get("/api/me/balance").json()
        self.assertEqual(balance["remaining"], 0)

    def test_one_day_too_many_is_refused(self):
        self.use_up(15)
        response = self.submit(MON, MON + timedelta(days=7))  # Mon–Mon = 6 days
        self.assert_error(
            response,
            "end_date",
            "This needs 6 working days, but you have 5 working days of annual leave left in 2030.",
        )

    def test_pending_requests_reserve_days(self):  # Q7
        self.use_up(15, status="PENDING")
        self.assert_error(self.submit(MON, MON + timedelta(days=7)), "end_date")

    def test_nothing_left(self):
        self.use_up(20)
        self.assert_error(self.submit(MON, MON), "end_date", "you have no working days")

    def test_rejected_and_cancelled_days_are_given_back(self):
        self.use_up(20, status="REJECTED")
        self.use_up(20, status="CANCELLED")
        self.assertEqual(self.submit(MON, MON).status_code, 201)

    def test_unpaid_leave_ignores_the_allowance(self):  # Q1
        self.use_up(20)
        self.assertEqual(self.submit(MON, MON, leave_type="UNPAID").status_code, 201)

    def test_each_year_has_its_own_allowance(self):  # Q5
        self.use_up(20)
        self.assertEqual(self.submit(date(2031, 1, 6), date(2031, 1, 10)).status_code, 201)


class CancelTests(RulesTestCase):  # R8, R9
    def setUp(self):
        super().setUp()
        self.request = LeaveRequest.objects.get(pk=self.submit(MON, MON + timedelta(days=2)).json()["id"])
        self.url = f"/api/leave-requests/{self.request.id}/cancel"

    def test_owner_cancels_pending_request(self):
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "CANCELLED")
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, "CANCELLED")
        self.assertIsNone(self.request.decided_by)  # a cancellation is not a manager decision
        event = self.request.events.last()  # R13
        self.assertEqual((event.from_status, event.to_status, event.actor), ("PENDING", "CANCELLED", self.eve))
        self.assertEqual(response.json()["events"][-1]["to_status"], "CANCELLED")

    def test_cancelling_twice_gives_409(self):
        self.client.post(self.url)
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json(), {"detail": "This request has already been cancelled."})
        self.assertEqual(self.request.events.count(), 2)

    def test_decided_request_cannot_be_cancelled(self):  # Q10
        LeaveRequest.objects.filter(pk=self.request.pk).update(status="APPROVED")
        response = self.client.post(self.url)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json(), {"detail": "This request has already been approved."})

    def test_manager_gets_403_and_others_404(self):
        for user, code in ((self.maya, 403), (self.other, 404)):
            self.client.force_login(user)
            self.assertEqual(self.client.post(self.url).status_code, code)
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, "PENDING")

    def test_cancelling_frees_the_dates_and_days(self):
        self.client.post(self.url)
        self.assertEqual(self.client.get("/api/me/balance").json()["pending_days"], 0)
        self.assertEqual(self.submit(MON, MON + timedelta(days=2)).status_code, 201)


class ApprovalAllowanceTests(RulesTestCase):  # R12
    def setUp(self):
        super().setUp()
        response = self.submit(MON, MON + timedelta(days=4))  # 5 days, pending
        self.request = LeaveRequest.objects.get(pk=response.json()["id"])
        self.client.force_login(self.maya)

    def approve(self):
        return self.client.post(f"/api/leave-requests/{self.request.id}/approve", {}, format="json")

    def assert_unchanged(self):
        self.request.refresh_from_db()
        self.assertEqual(self.request.status, "PENDING")
        self.assertIsNone(self.request.decided_by)
        self.assertEqual(self.request.events.count(), 1)

    def test_request_is_not_counted_twice(self):
        self.use_up(15)  # 15 approved + this request's 5 = exactly 20
        self.assertEqual(self.approve().status_code, 200)

    def test_other_requests_approved_after_submission(self):
        # e.g. entered by an admin after this request was submitted: 16 + 5 > 20.
        self.use_up(16)
        response = self.approve()
        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.json()["detail"],
            "Approving this would go over Eve Evans's 2030 allowance: it needs 5 working days, "
            "but only 4 working days are left after their other approved and pending requests.",
        )
        self.assert_unchanged()

    def test_allowance_lowered_after_submission(self):
        User.objects.filter(pk=self.eve.pk).update(annual_allowance=4)
        self.assertEqual(self.approve().status_code, 409)
        self.assert_unchanged()

    def test_rejecting_is_still_possible(self):
        self.use_up(16)
        url = f"/api/leave-requests/{self.request.id}/reject"
        self.assertEqual(self.client.post(url, {"comment": "No days left"}, format="json").status_code, 200)

    def test_unpaid_leave_is_not_checked(self):
        LeaveRequest.objects.filter(pk=self.request.pk).update(leave_type="UNPAID")
        self.use_up(20)
        self.assertEqual(self.approve().status_code, 200)


class BalanceYearTests(RulesTestCase):
    def balance(self, query=""):
        return self.client.get(f"/api/me/balance{query}")

    def test_defaults_to_this_year(self):
        self.assertEqual(self.balance().json()["year"], 2030)

    def test_next_year_counts_only_next_years_leave(self):
        self.use_up(3, year=2030)
        self.use_up(7, year=2031)
        data = self.balance("?year=2031").json()
        self.assertEqual((data["year"], data["approved_days"], data["remaining"]), (2031, 7, 13))

    def test_other_years_are_refused(self):
        for year in ("2029", "2032", "abc", ""):
            with self.subTest(year=year):
                response = self.balance(f"?year={year}")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json(), {"year": ["Choose 2030 or 2031."]})


class ServiceLayerTests(RulesTestCase):
    def test_service_validates_even_without_the_api(self):
        """Rules live in the service, so any caller (admin action, script) is checked too."""
        with self.assertRaises(ValidationError):
            create_leave_request(
                self.eve, leave_type="ANNUAL", start_date=TODAY - timedelta(days=1), end_date=TODAY
            )
        self.assertEqual(LeaveRequestEvent.objects.count(), 0)


class SimultaneousSubmissionTests(TransactionTestCase):
    """TransactionTestCase really commits, so two connections can compete for the employee row."""

    def test_second_identical_submission_waits_and_is_refused(self):
        from .test_requests import MONDAY, WEDNESDAY  # next year: always in the future

        eve = User.objects.create_user("eve@example.test")
        dates = {"leave_type": "ANNUAL", "start_date": MONDAY, "end_date": WEDNESDAY}
        outcomes = []

        def submit_again():  # a double click, arriving while the first submission is being saved
            try:
                create_leave_request(eve, **dates)
                outcomes.append("saved")
            except ValidationError as error:
                outcomes.append(list(error.detail))
            finally:
                connection.close()

        second = Thread(target=submit_again)
        with transaction.atomic():
            create_leave_request(eve, **dates)
            second.start()
            second.join(timeout=0.5)
            self.assertTrue(second.is_alive())  # waiting for the employee lock
        second.join(timeout=10)

        self.assertEqual(outcomes, [["start_date"]])  # R5: overlaps the first one
        self.assertEqual(LeaveRequest.objects.filter(employee=eve).count(), 1)
