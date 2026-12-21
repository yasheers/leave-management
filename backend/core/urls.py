from django.urls import path

from . import auth_views, request_views, views

urlpatterns = [
    path("health", views.health, name="health"),
    path("auth/csrf", auth_views.csrf, name="auth-csrf"),
    path("auth/login", auth_views.login_view, name="auth-login"),
    path("auth/logout", auth_views.logout_view, name="auth-logout"),
    path("auth/me", auth_views.me, name="auth-me"),
    path("me/balance", request_views.my_balance, name="my-balance"),
    path("leave-requests", request_views.leave_requests, name="leave-requests"),
    path(
        "leave-requests/<int:pk>", request_views.leave_request_detail, name="leave-request-detail"
    ),
    path("leave-requests/<int:pk>/approve", request_views.approve, name="leave-request-approve"),
    path("leave-requests/<int:pk>/reject", request_views.reject, name="leave-request-reject"),
    path("leave-requests/<int:pk>/cancel", request_views.cancel, name="leave-request-cancel"),
    path("team/leave-requests", request_views.team_leave_requests, name="team-leave-requests"),
]
