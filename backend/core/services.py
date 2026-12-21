"""Business rules and state changes for leave requests. Views call these; rules live only here."""

from datetime import date

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException, ValidationError

from .models import LeaveRequest, LeaveRequestEvent, User, count_working_days

Status = LeaveRequest.Status


class RequestNotPending(APIException):
    """R8: only a pending request can change. DRF turns this into a 409 Conflict response."""

    status_code = status.HTTP_409_CONFLICT

    def __init__(self, request: LeaveRequest):
        super().__init__(f"This request has already been {request.get_status_display().lower()}.")


class AllowanceExceeded(APIException):
    """R12: approving would take the employee over their annual allowance."""

    status_code = status.HTTP_409_CONFLICT


def visible_requests(user: User):
    """Every request this user may see. All endpoints start from here, so they always agree."""
    visible = Q(employee=user)  # A2: your own requests
    if user.is_manager:
        visible |= Q(employee__manager=user)  # A3: requests of your direct reports
    return LeaveRequest.objects.filter(visible)


# --- Balance ---


def annual_balance(employee: User, year: int, exclude_request_id: int | None = None) -> dict:
    """Annual leave used and left in one calendar year. Unpaid leave never affects it (Q1).

    exclude_request_id leaves one request out, so R12 doesn't count the request being approved twice.
    """
    requests = employee.leave_requests.filter(
        leave_type=LeaveRequest.LeaveType.ANNUAL, start_date__year=year
    )
    if exclude_request_id is not None:
        requests = requests.exclude(pk=exclude_request_id)
    totals = requests.aggregate(
        approved=Sum("working_days", filter=Q(status=Status.APPROVED), default=0),
        pending=Sum("working_days", filter=Q(status=Status.PENDING), default=0),
    )
    return {
        "year": year,
        "allowance": employee.annual_allowance,
        "approved_days": totals["approved"],
        "pending_days": totals["pending"],
        # Q7: pending requests reserve balance while they wait for a decision.
        "remaining": employee.annual_allowance - totals["approved"] - totals["pending"],
    }


# --- Messages ---


def _days(count: int) -> str:
    return f"{count} working day" if count == 1 else f"{count} working days"


def _date_range(start: date, end: date) -> str:
    def fmt(day):
        return f"{day.day} {day:%b %Y}"  # e.g. "4 Jan 2027"

    return fmt(start) if start == end else f"{fmt(start)} – {fmt(end)}"


# --- Creating a request ---


def validate_new_request(employee: User, *, leave_type, start_date, end_date) -> int:
    """Check R1–R6 and return the number of working days. Raises ValidationError (400)."""

    def fail(field, message):
        raise ValidationError({field: [message]})

    if end_date < start_date:  # R1
        fail("end_date", "End date must be on or after the start date.")
    if start_date < timezone.localdate():  # R2
        fail("start_date", "Start date can't be in the past.")
    # R3. Checked before counting days, so a huge range can't overflow working_days (defect D5).
    if start_date.year != end_date.year:
        fail("end_date", "Requests can't span two calendar years — split it into two requests.")

    working_days = count_working_days(start_date, end_date)
    if working_days == 0:  # R4
        fail("end_date", "These dates only cover a weekend. Include at least one weekday.")

    # R5: inclusive dates, so a request ending on the day another starts also overlaps.
    clash = (
        employee.leave_requests.filter(
            status__in=[Status.PENDING, Status.APPROVED],
            start_date__lte=end_date,
            end_date__gte=start_date,
        )
        .order_by("start_date")
        .first()
    )
    if clash:
        fail(
            "start_date",
            f"These dates overlap your {clash.get_status_display().lower()} request for "
            f"{_date_range(clash.start_date, clash.end_date)}.",
        )

    if leave_type == LeaveRequest.LeaveType.ANNUAL:  # R6
        remaining = annual_balance(employee, start_date.year)["remaining"]
        if working_days > remaining:
            left = _days(remaining) if remaining > 0 else "no working days"
            fail(
                "end_date",
                f"This needs {_days(working_days)}, but you have {left} of annual leave left in "
                f"{start_date.year}. Pending requests count until they are decided.",
            )
    return working_days


@transaction.atomic  # The request and its history entry are saved together, or not at all.
def create_leave_request(employee: User, *, leave_type, start_date, end_date, reason=""):
    # Lock the employee, so two submissions at the same moment are checked one after the other
    # and can't both pass the overlap (R5) and allowance (R6) checks.
    User.objects.select_for_update().get(pk=employee.pk)
    working_days = validate_new_request(
        employee, leave_type=leave_type, start_date=start_date, end_date=end_date
    )
    request = LeaveRequest.objects.create(
        employee=employee,
        leave_type=leave_type,
        start_date=start_date,
        end_date=end_date,
        working_days=working_days,
        reason=reason,
        status=Status.PENDING,
    )
    # R13: record every state change. An empty from_status means "created".
    LeaveRequestEvent.objects.create(
        request=request, actor=employee, from_status="", to_status=Status.PENDING
    )
    return request


# --- Changing status ---


def _lock_pending(request_id: int) -> LeaveRequest:
    """Lock the row and check it is still pending (R8).

    Q14: a second change arriving at the same time waits here until the first one is saved,
    then reads the new status and is refused.
    """
    request = LeaveRequest.objects.select_for_update().get(pk=request_id)
    if request.status != Status.PENDING:
        raise RequestNotPending(request)
    return request


def _change_status(request, *, actor, new_status, comment=""):
    old_status = request.status
    request.status = new_status
    request.save()
    LeaveRequestEvent.objects.create(  # R13
        request=request, actor=actor, from_status=old_status, to_status=new_status, comment=comment
    )


@transaction.atomic
def decide_leave_request(request_id: int, *, manager: User, new_status: str, comment: str):
    """Approve or reject a pending request. The caller has checked that `manager` may do this."""
    request = _lock_pending(request_id)

    # R12: re-check the allowance. Pending requests already reserve days (Q7), so this only
    # fails if the allowance was lowered or data was changed outside the API since submission.
    if new_status == Status.APPROVED and request.leave_type == LeaveRequest.LeaveType.ANNUAL:
        year = request.start_date.year
        others = annual_balance(request.employee, year, exclude_request_id=request.id)
        if request.working_days > others["remaining"]:
            left = max(others["remaining"], 0)
            raise AllowanceExceeded(
                f"Approving this would go over {request.employee}'s {year} allowance: it needs "
                f"{_days(request.working_days)}, but only {_days(left)} are left after their "
                f"other approved and pending requests."
            )

    request.decided_by = manager
    request.decided_at = timezone.now()
    request.decision_comment = comment
    _change_status(request, actor=manager, new_status=new_status, comment=comment)
    return request


@transaction.atomic
def cancel_leave_request(request_id: int, *, employee: User):
    """R9: the owner withdraws a pending request. The caller has checked `employee` owns it."""
    request = _lock_pending(request_id)
    _change_status(request, actor=employee, new_status=Status.CANCELLED)
    return request
