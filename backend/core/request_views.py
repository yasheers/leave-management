"""Leave request endpoints for employees and managers.

Every query starts from visible_requests(), so a request the user may not see is always a 404 (A4).
"""

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from .models import LeaveRequest, User
from .serializers import (
    ApproveSerializer,
    LeaveRequestCreateSerializer,
    LeaveRequestDetailSerializer,
    LeaveRequestSerializer,
    ManagerRequestDetailSerializer,
    RejectSerializer,
    TeamRequestSerializer,
)
from .services import (
    annual_balance,
    cancel_leave_request,
    create_leave_request,
    decide_leave_request,
    visible_requests,
)


# --- Employee ---


@api_view(["GET", "POST"])
def leave_requests(request):
    if request.method == "POST":
        return _create(request)

    # A2: only the signed-in user's own requests, newest first.
    own_requests = (
        visible_requests(request.user).filter(employee=request.user).order_by("-created_at", "-id")
    )
    return Response(LeaveRequestSerializer(own_requests, many=True).data)


def _create(request):
    # Q12: managers do not request leave in this version.
    if request.user.role != User.Role.EMPLOYEE:
        raise PermissionDenied("Only employees can request leave.")

    serializer = LeaveRequestCreateSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    # A6: the employee comes from the session, never from the submitted data.
    leave_request = create_leave_request(request.user, **serializer.validated_data)
    return Response(
        LeaveRequestDetailSerializer(leave_request).data, status=status.HTTP_201_CREATED
    )


@api_view(["GET"])
def my_balance(request):
    """?year=YYYY: this year (default) or next year, the only years people can book (R2, R3)."""
    this_year = timezone.localdate().year
    year = request.query_params.get("year", str(this_year))
    if year not in (str(this_year), str(this_year + 1)):
        raise ValidationError({"year": [f"Choose {this_year} or {this_year + 1}."]})
    return Response(annual_balance(request.user, int(year)))


@api_view(["POST"])
def cancel(request, pk):
    # A4: 404 if the user can't see the request at all.
    leave_request = get_object_or_404(visible_requests(request.user), pk=pk)
    # R9: only the owner may cancel. Their manager can see it, but gets 403.
    if leave_request.employee_id != request.user.id:
        raise PermissionDenied("Only the employee who made this request can cancel it.")
    cancel_leave_request(pk, employee=request.user)  # raises 409 if no longer pending
    return _detail_response(request.user, pk)


# --- Employee and manager ---


@api_view(["GET"])
def leave_request_detail(request, pk):
    return _detail_response(request.user, pk)


def _detail_response(user, pk):
    leave_request = get_object_or_404(
        visible_requests(user)
        .select_related("employee", "decided_by")
        .prefetch_related("events__actor"),
        pk=pk,
    )
    is_owner = leave_request.employee_id == user.id
    serializer_class = LeaveRequestDetailSerializer if is_owner else ManagerRequestDetailSerializer
    return Response(serializer_class(leave_request).data)


# --- Manager ---


@api_view(["GET"])
def team_leave_requests(request):
    """The manager's queue: ?status=pending (default) or ?status=decided."""
    if not request.user.is_manager:
        raise PermissionDenied("Only managers can view team requests.")

    team_requests = (
        visible_requests(request.user)
        .filter(employee__manager=request.user)
        .select_related("employee")
    )
    wanted = request.query_params.get("status", "pending")
    if wanted == "pending":
        # Oldest first, so nobody is left waiting.
        rows = team_requests.filter(status=LeaveRequest.Status.PENDING).order_by("created_at", "id")
    elif wanted == "decided":
        rows = team_requests.exclude(status=LeaveRequest.Status.PENDING).order_by(
            "-updated_at", "-id"
        )
    else:
        raise ValidationError({"status": ["Use 'pending' or 'decided'."]})
    return Response(TeamRequestSerializer(rows, many=True).data)


@api_view(["POST"])
def approve(request, pk):
    return _decide(request, pk, LeaveRequest.Status.APPROVED, ApproveSerializer)


@api_view(["POST"])
def reject(request, pk):
    return _decide(request, pk, LeaveRequest.Status.REJECTED, RejectSerializer)


def _decide(request, pk, new_status, serializer_class):
    # A4: 404 if the user can't see the request at all.
    leave_request = get_object_or_404(
        visible_requests(request.user).select_related("employee"), pk=pk
    )
    # R10/A5: 403 if they can see it but are not the employee's manager (e.g. it is their own).
    if not request.user.is_manager or leave_request.employee.manager_id != request.user.id:
        raise PermissionDenied("Only the employee's manager can approve or reject this request.")

    serializer = serializer_class(data=request.data)
    serializer.is_valid(raise_exception=True)
    decide_leave_request(  # raises 409 if the request is no longer pending
        pk,
        manager=request.user,
        new_status=new_status,
        comment=serializer.validated_data["comment"],
    )
    return _detail_response(request.user, pk)
