from rest_framework.permissions import BasePermission


class IsTrustedController(BasePermission):
    """Simulation-only controller identity permission."""

    message = "Trusted controller credentials are required."

    def has_permission(self, request, view):

        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.is_staff
            and user.username == "controller_simulator"
        )


class IsOperator(BasePermission):
    """Allow authenticated staff operators."""

    message = "Operator credentials are required."

    def has_permission(self, request, view):

        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.is_staff
            and user.username != "controller_simulator"
        )
