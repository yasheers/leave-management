"""Business operations on leave requests. Every state change belongs here, not in the views."""

from django.db import transaction
from django.db.models import Q, Sum
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import APIException

from .models import LeaveRequest, LeaveRequestEvent, User, count_working_days


class RequestNotPending(APIException):
    """R8/R10: a decision is final. DRF turns this into a 409 Conflict response."""

    status_code = status.HTTP_409_CONFLICT

    def __init__(self, request: LeaveRequest):
        super().__init__(f"This request has already been {request.get_status_display().lower()}.")


def visible_requests(user: User):
    """Every request this user may see. All endpoints start from here, so they always agree."""
    visible = Q(employee=user)  # A2: your own requests
    if user.is_manager:
        visible |= Q(employee__manager=user)  # A3: requests of your direct reports
    return LeaveRequest.objects.filter(visible)


@transaction.atomic  # The request and its history entry are saved together, or not at all.
def create_leave_request(employee: User, *, leave_type, start_date, end_date, reason=""):
    request = LeaveRequest.objects.create(
        employee=employee,
        leave_type=leave_type,
        start_date=start_date,
        end_date=end_date,
        working_days=count_working_days(start_date, end_date),
        reason=reason,
        status=LeaveRequest.Status.PENDING,
    )
    # R13: record every state change. An empty from_status means "created".
    LeaveRequestEvent.objects.create(
        request=request, actor=employee, from_status="", to_status=LeaveRequest.Status.PENDING
    )
    return request


@transaction.atomic
def decide_leave_request(request_id: int, *, manager: User, new_status: str, comment: str):
    """Approve or reject a pending request. The caller has checked that `manager` may do this."""
    # Q14: lock the row. A second decision arriving at the same time waits here until the first
    # one is saved, then reads the new status and is refused below.
    request = LeaveRequest.objects.select_for_update().get(pk=request_id)
    if request.status != LeaveRequest.Status.PENDING:
        raise RequestNotPending(request)

    # TODO (#9): R12, re-check the annual leave balance here before approving.

    old_status = request.status
    request.status = new_status
    request.decided_by = manager
    request.decided_at = timezone.now()
    request.decision_comment = comment
    request.save()
    LeaveRequestEvent.objects.create(  # R13
        request=request,
        actor=manager,
        from_status=old_status,
        to_status=new_status,
        comment=comment,
    )
    return request


def annual_balance(employee: User, year: int) -> dict:
    """Annual leave used and left in one calendar year. Unpaid leave never affects it (Q1)."""
    totals = employee.leave_requests.filter(
        leave_type=LeaveRequest.LeaveType.ANNUAL, start_date__year=year
    ).aggregate(
        approved=Sum("working_days", filter=Q(status=LeaveRequest.Status.APPROVED), default=0),
        pending=Sum("working_days", filter=Q(status=LeaveRequest.Status.PENDING), default=0),
    )
    return {
        "year": year,
        "allowance": employee.annual_allowance,
        "approved_days": totals["approved"],
        "pending_days": totals["pending"],
        # Q7: pending requests reserve balance while they wait for a decision.
        "remaining": employee.annual_allowance - totals["approved"] - totals["pending"],
    }
