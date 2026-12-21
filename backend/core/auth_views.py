"""Sign in, sign out and "who am I" endpoints, using Django's session auth."""

from django.contrib.auth import authenticate, login, logout
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .serializers import LoginSerializer, UserSerializer


@ensure_csrf_cookie
@api_view(["GET"])
@permission_classes([AllowAny])
def csrf(request):
    """Set the csrftoken cookie so the browser can send it back as X-CSRFToken."""
    return Response({"detail": "CSRF cookie set."})


@api_view(["POST"])
@permission_classes([AllowAny])
def login_view(request):
    # DRF only checks CSRF for users who are already signed in. Check it here too, so another
    # site cannot sign a visitor in to an account the attacker controls (login CSRF).
    SessionAuthentication().enforce_csrf(request)  # raises 403 on failure

    serializer = LoginSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    # Emails are stored in lower case. authenticate() returns None for an unknown email,
    # a wrong password AND an inactive user, so all three get the same response.
    user = authenticate(
        request,
        email=serializer.validated_data["email"].lower(),
        password=serializer.validated_data["password"],
    )
    if user is None:
        # One generic message, so the API does not reveal which emails have accounts.
        return Response(
            {"detail": "Incorrect email or password."}, status=status.HTTP_400_BAD_REQUEST
        )

    login(request, user)  # Also rotates the session id, which prevents session fixation.
    return Response(UserSerializer(user).data)


@api_view(["POST"])
def logout_view(request):
    logout(request)  # Deletes the session on the server, not just the cookie.
    return Response(status=status.HTTP_204_NO_CONTENT)


@api_view(["GET"])
def me(request):
    """The current user. A1: the default IsAuthenticated permission gives 403 when signed out."""
    return Response(UserSerializer(request.user).data)
