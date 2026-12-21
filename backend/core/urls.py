from django.urls import path

from . import auth_views, views

urlpatterns = [
    path("health", views.health, name="health"),
    path("auth/csrf", auth_views.csrf, name="auth-csrf"),
    path("auth/login", auth_views.login_view, name="auth-login"),
    path("auth/logout", auth_views.logout_view, name="auth-logout"),
    path("auth/me", auth_views.me, name="auth-me"),
]
