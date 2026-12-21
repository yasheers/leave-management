"""Leave request endpoints for employees."""

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from .models import LeaveRequest, User
from .serializers import (
    LeaveRequestCreateSerializer,
    LeaveRequestDetailSerializer,
    LeaveRequestSerializer,
)
from .services import annual_balance, create_leave_request


@api_view(["GET", "POST"])
def leave_requests(request):
    if request.method == "POST":
        return _create(request)

    # A2: only the signed-in user's own requests, newest first.
    own_requests = LeaveRequest.objects.filter(employee=request.user).order_by("-created_at", "-id")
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
def leave_request_detail(request, pk):
    # A4: searching only the user's own requests makes someone else's request a 404,
    # exactly like one that does not exist.
    own_requests = LeaveRequest.objects.filter(employee=request.user)
    leave_request = get_object_or_404(
        own_requests.select_related("decided_by").prefetch_related("events__actor"), pk=pk
    )
    return Response(LeaveRequestDetailSerializer(leave_request).data)


@api_view(["GET"])
def my_balance(request):
    return Response(annual_balance(request.user, timezone.localdate().year))
