from rest_framework import serializers

from .models import User


class UserSerializer(serializers.ModelSerializer):
    """The signed-in user as shown to the browser. Read-only; never includes the password."""

    full_name = serializers.SerializerMethodField()
    manager_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "manager_name",
            "annual_allowance",
        ]
        read_only_fields = fields

    def get_full_name(self, user) -> str:
        return str(user)  # User.__str__: full name, or email if no name is set

    def get_manager_name(self, user) -> str | None:
        return str(user.manager) if user.manager else None


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    # Spaces can be a real part of a password, so they must not be trimmed.
    password = serializers.CharField(trim_whitespace=False)
