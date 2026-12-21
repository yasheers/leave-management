"""Business operations on leave requests. Every state change belongs here, not in the views."""

from django.db import transaction
from django.db.models import Q, Sum

from .models import LeaveRequest, LeaveRequestEvent, User, count_working_days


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
