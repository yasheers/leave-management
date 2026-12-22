"""
Repeatable sample data for local development and review.

    docker compose exec backend python manage.py seed_demo

Safe to run any number of times:
- Users are created or reset to the values below. A password is only reset if
  it no longer matches DEMO_PASSWORD, so signed-in sessions survive a restart.
- Sample leave requests are only added for a user who has no requests yet,
  so data created while testing is never overwritten or duplicated.

All accounts are SYNTHETIC assessment users. No real people or credentials.
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from core.models import LeaveRequest, LeaveRequestEvent, User, count_working_days

DEMO_PASSWORD = "LeaveDemo!2026"

MANAGERS = [
    {"email": "maya.manager@grubbs.test", "first_name": "Maya", "last_name": "Manager"},
    {"email": "omar.manager@grubbs.test", "first_name": "Omar", "last_name": "Okafor"},
]

# (email, first, last, manager email)
EMPLOYEES = [
    ("alice.employee@grubbs.test", "Alice", "Andrews", "maya.manager@grubbs.test"),
    ("ben.employee@grubbs.test", "Ben", "Bauer", "maya.manager@grubbs.test"),
    ("chloe.employee@grubbs.test", "Chloe", "Chen", "omar.manager@grubbs.test"),
]


def next_weekday(day, weekday):
    """First date on or after `day` that falls on `weekday` (0=Mon)."""
    return day + timedelta(days=(weekday - day.weekday()) % 7)


class Command(BaseCommand):
    help = "Create or reset synthetic demo users and sample leave requests."

    @transaction.atomic
    def handle(self, *args, **options):
        managers = {}
        for data in MANAGERS:
            managers[data["email"]] = self._upsert_user(
                data["email"], data["first_name"], data["last_name"], User.Role.MANAGER, None
            )

        employees = {}
        for email, first, last, manager_email in EMPLOYEES:
            employees[email] = self._upsert_user(
                email, first, last, User.Role.EMPLOYEE, managers[manager_email]
            )

        self._sample_requests(employees, managers)

        self.stdout.write(self.style.SUCCESS("Demo data ready."))
        self.stdout.write(f"All demo users share the password: {DEMO_PASSWORD}")
        for email in [*managers, *employees]:
            self.stdout.write(f"  - {email}")

    def _upsert_user(self, email, first, last, role, manager):
        user, created = User.objects.update_or_create(
            email=email,
            defaults={
                "first_name": first,
                "last_name": last,
                "role": role,
                "manager": manager,
                "annual_allowance": 20,
                "is_active": True,
            },
        )
        # Only (re)set the password when needed. set_password makes a new hash
        # every time, and Django ends sessions created with the old hash, so
        # resetting it on every start would sign every demo user out.
        if created or not user.check_password(DEMO_PASSWORD):
            user.set_password(DEMO_PASSWORD)
            user.save(update_fields=["password"])
        return user

    def _sample_requests(self, employees, managers):
        today = timezone.localdate()
        maya = managers["maya.manager@grubbs.test"]

        alice = employees["alice.employee@grubbs.test"]
        if not alice.leave_requests.exists():
            # A pending request two weeks out (Mon–Wed) for the manager to review.
            start = next_weekday(today + timedelta(days=14), 0)
            self._create(alice, LeaveRequest.LeaveType.ANNUAL, start, start + timedelta(days=2),
                         "Family visit")
            # An already-approved request further out (Mon–Fri).
            start = next_weekday(today + timedelta(days=35), 0)
            self._create(alice, LeaveRequest.LeaveType.ANNUAL, start, start + timedelta(days=4),
                         "Holiday", decision=(LeaveRequest.Status.APPROVED, maya, "Enjoy your break."))

        ben = employees["ben.employee@grubbs.test"]
        if not ben.leave_requests.exists():
            # A rejected request with a reason, so the employee view has an outcome to show.
            start = next_weekday(today + timedelta(days=21), 3)
            self._create(ben, LeaveRequest.LeaveType.UNPAID, start, start + timedelta(days=1),
                         "Moving house",
                         decision=(LeaveRequest.Status.REJECTED, maya,
                                   "Team is short-staffed that week — could you move it by a week?"))
        # Chloe starts with no requests (empty state).

    def _create(self, employee, leave_type, start, end, reason, decision=None):
        request = LeaveRequest.objects.create(
            employee=employee,
            leave_type=leave_type,
            start_date=start,
            end_date=end,
            working_days=count_working_days(start, end),
            reason=reason,
        )
        LeaveRequestEvent.objects.create(
            request=request, actor=employee, from_status="", to_status=LeaveRequest.Status.PENDING
        )
        if decision:
            status, manager, comment = decision
            request.status = status
            request.decided_by = manager
            request.decided_at = timezone.now()
            request.decision_comment = comment
            request.save()
            LeaveRequestEvent.objects.create(
                request=request,
                actor=manager,
                from_status=LeaveRequest.Status.PENDING,
                to_status=status,
                comment=comment,
            )
