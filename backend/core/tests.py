from io import StringIO
from datetime import date

from django.core.management import call_command
from django.test import TestCase

from .models import LeaveRequest, User, count_working_days


class WorkingDaysTests(TestCase):
    def test_single_weekday(self):
        self.assertEqual(count_working_days(date(2027, 1, 4), date(2027, 1, 4)), 1)  # Monday

    def test_full_week_excludes_weekend(self):
        self.assertEqual(count_working_days(date(2027, 1, 4), date(2027, 1, 10)), 5)  # Mon–Sun

    def test_weekend_only_is_zero(self):
        self.assertEqual(count_working_days(date(2027, 1, 9), date(2027, 1, 10)), 0)  # Sat–Sun

    def test_end_before_start_is_zero(self):
        self.assertEqual(count_working_days(date(2027, 1, 10), date(2027, 1, 4)), 0)


class SeedDemoTests(TestCase):
    def test_seed_is_repeatable(self):
        call_command("seed_demo", stdout=StringIO())
        users_first = User.objects.count()
        requests_first = LeaveRequest.objects.count()

        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(User.objects.count(), users_first)
        self.assertEqual(LeaveRequest.objects.count(), requests_first)

    def test_seed_creates_roles_and_reporting_lines(self):
        call_command("seed_demo", stdout=StringIO())
        maya = User.objects.get(email="maya.manager@grubbs.test")
        self.assertTrue(maya.is_manager)
        self.assertEqual(
            set(maya.direct_reports.values_list("email", flat=True)),
            {"alice.employee@grubbs.test", "ben.employee@grubbs.test"},
        )
        self.assertTrue(maya.check_password("LeaveDemo!2026"))

    def test_seeding_again_keeps_existing_sessions(self):
        # The seed runs on every backend start; it must not sign people out.
        call_command("seed_demo", stdout=StringIO())
        self.client.force_login(User.objects.get(email="alice.employee@grubbs.test"))
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    def test_seeding_again_restores_a_changed_password(self):
        call_command("seed_demo", stdout=StringIO())
        alice = User.objects.get(email="alice.employee@grubbs.test")
        alice.set_password("something-else")
        alice.save()

        call_command("seed_demo", stdout=StringIO())
        alice.refresh_from_db()
        self.assertTrue(alice.check_password("LeaveDemo!2026"))


class HealthTests(TestCase):
    def test_public_and_reports_the_database(self):
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "database": "postgresql"})
