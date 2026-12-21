from datetime import date, timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models import F, Q


def count_working_days(start: date, end: date) -> int:
    """Number of Monday–Friday days from start to end, inclusive.

    Public holidays are not modelled (documented limitation).
    """
    if end < start:
        return 0
    days = 0
    current = start
    while current <= end:
        if current.weekday() < 5:  # 0=Mon ... 4=Fri
            days += 1
        current += timedelta(days=1)
    return days


class UserManager(BaseUserManager):
    """Users sign in with email instead of a username."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        if not email:
            raise ValueError("An email address is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    class Role(models.TextChoices):
        EMPLOYEE = "EMPLOYEE", "Employee"
        MANAGER = "MANAGER", "Manager"

    username = None
    email = models.EmailField("email address", unique=True)
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.EMPLOYEE)
    # Each employee reports to exactly one manager (Q11). Managers have no manager (Q12).
    manager = models.ForeignKey(
        "self",
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="direct_reports",
        limit_choices_to={"role": Role.MANAGER},
    )
    # Annual leave allowance in working days per calendar year (Q6).
    annual_allowance = models.PositiveSmallIntegerField(default=20)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()

    class Meta:
        ordering = ["first_name", "last_name"]

    def __str__(self) -> str:
        return self.get_full_name() or self.email

    @property
    def is_manager(self) -> bool:
        return self.role == self.Role.MANAGER


class LeaveRequest(models.Model):
    class LeaveType(models.TextChoices):
        ANNUAL = "ANNUAL", "Annual leave"
        UNPAID = "UNPAID", "Unpaid leave"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    employee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="leave_requests"
    )
    leave_type = models.CharField(max_length=10, choices=LeaveType.choices)
    start_date = models.DateField()
    end_date = models.DateField()
    # Calculated by the server on create; never trusted from the client.
    working_days = models.PositiveSmallIntegerField()
    reason = models.TextField(blank=True, max_length=500)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True
    )

    # Decision details (filled when approved or rejected).
    decided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="decisions",
    )
    decided_at = models.DateTimeField(null=True, blank=True)
    decision_comment = models.TextField(blank=True, max_length=500)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # Database-level guard for rule R1, in addition to API validation.
            models.CheckConstraint(
                condition=Q(end_date__gte=F("start_date")),
                name="leave_end_on_or_after_start",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.employee} · {self.get_leave_type_display()} · {self.start_date} → {self.end_date} ({self.status})"


class LeaveRequestEvent(models.Model):
    """Audit trail: one row per state change (rule R13)."""

    request = models.ForeignKey(LeaveRequest, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    # Empty from_status means the request was created.
    from_status = models.CharField(max_length=10, choices=LeaveRequest.Status.choices, blank=True)
    to_status = models.CharField(max_length=10, choices=LeaveRequest.Status.choices)
    comment = models.TextField(blank=True, max_length=500)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self) -> str:
        return f"{self.request_id}: {self.from_status or 'NEW'} → {self.to_status} by {self.actor}"
