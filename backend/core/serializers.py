from rest_framework import serializers

from .models import LeaveRequest, LeaveRequestEvent, User, count_working_days
from .services import annual_balance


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


class LeaveRequestCreateSerializer(serializers.ModelSerializer):
    """Validates a new request. Any other submitted field (status, working_days...) is ignored."""

    class Meta:
        model = LeaveRequest
        # R7: "reason" is optional with a 500 character limit, both taken from the model field.
        fields = ["leave_type", "start_date", "end_date", "reason"]

    def validate(self, data):
        # R1: the end date cannot be before the start date.
        if data["end_date"] < data["start_date"]:
            raise serializers.ValidationError(
                {"end_date": ["End date must be on or after the start date."]}
            )
        # R4: at least one working day.
        if count_working_days(data["start_date"], data["end_date"]) == 0:
            raise serializers.ValidationError(
                {"end_date": ["These dates only cover a weekend. Include at least one weekday."]}
            )
        return data


class LeaveRequestSerializer(serializers.ModelSerializer):
    """One row in a list of requests."""

    class Meta:
        model = LeaveRequest
        fields = [
            "id",
            "leave_type",
            "start_date",
            "end_date",
            "working_days",
            "status",
            "created_at",
        ]
        read_only_fields = fields


class LeaveRequestEventSerializer(serializers.ModelSerializer):
    actor_name = serializers.SerializerMethodField()

    class Meta:
        model = LeaveRequestEvent
        fields = ["id", "actor_name", "from_status", "to_status", "comment", "created_at"]
        read_only_fields = fields

    def get_actor_name(self, event) -> str:
        return str(event.actor)


class LeaveRequestDetailSerializer(LeaveRequestSerializer):
    """A single request with its decision and full history (R13)."""

    decided_by_name = serializers.SerializerMethodField()
    events = LeaveRequestEventSerializer(many=True, read_only=True)

    class Meta(LeaveRequestSerializer.Meta):
        fields = [
            *LeaveRequestSerializer.Meta.fields,
            "reason",
            "decided_by_name",
            "decided_at",
            "decision_comment",
            "events",
        ]
        read_only_fields = fields

    def get_decided_by_name(self, leave_request) -> str | None:
        return str(leave_request.decided_by) if leave_request.decided_by else None


class TeamRequestSerializer(LeaveRequestSerializer):
    """One row in a manager's list: also says whose request it is."""

    employee_name = serializers.SerializerMethodField()
    employee_email = serializers.EmailField(source="employee.email", read_only=True)

    class Meta(LeaveRequestSerializer.Meta):
        fields = [
            *LeaveRequestSerializer.Meta.fields,
            "employee_name",
            "employee_email",
            "decided_at",
            "updated_at",
        ]
        read_only_fields = fields

    def get_employee_name(self, leave_request) -> str:
        return str(leave_request.employee)


class ManagerRequestDetailSerializer(LeaveRequestDetailSerializer):
    """What a manager needs to decide: the request, who asked, and their balance."""

    employee_name = serializers.SerializerMethodField()
    employee_email = serializers.EmailField(source="employee.email", read_only=True)
    employee_balance = serializers.SerializerMethodField()

    class Meta(LeaveRequestDetailSerializer.Meta):
        fields = [
            *LeaveRequestDetailSerializer.Meta.fields,
            "employee_name",
            "employee_email",
            "employee_balance",
        ]
        read_only_fields = fields

    def get_employee_name(self, leave_request) -> str:
        return str(leave_request.employee)

    def get_employee_balance(self, leave_request) -> dict:
        # Balances are per calendar year (Q5), so use the year this leave starts in.
        return annual_balance(leave_request.employee, leave_request.start_date.year)


class ApproveSerializer(serializers.Serializer):
    comment = serializers.CharField(required=False, allow_blank=True, default="", max_length=500)


class RejectSerializer(serializers.Serializer):
    # R11: 1-500 characters. DRF trims spaces first, so a comment of only spaces is "blank".
    _missing = "Please give a reason, so the employee understands the decision."
    comment = serializers.CharField(
        max_length=500, error_messages={"required": _missing, "blank": _missing}
    )
