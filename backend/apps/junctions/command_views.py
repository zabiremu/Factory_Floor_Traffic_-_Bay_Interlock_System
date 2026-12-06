from rest_framework.authentication import (
    BasicAuthentication,
    SessionAuthentication,
)

from rest_framework.permissions import IsAuthenticated
from rest_framework.views import APIView

from .command_serializers import JunctionCommandSerializer
from .manual_permissions import IsManualOperator
from .manual_views import execute_manual_operation

from .services.manual_override_service import (
    request_manual_override,
    return_to_automatic,
)


class JunctionCommandAPIView(APIView):

    authentication_classes = [
        BasicAuthentication,
        SessionAuthentication,
    ]

    permission_classes = [
        IsAuthenticated,
        IsManualOperator,
    ]

    def post(self, request, junction_id):

        serializer = JunctionCommandSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        data = serializer.validated_data.copy()

        command_type = data.pop("command_type")

        if command_type == "MANUAL_GREEN_REQUEST":

            service = request_manual_override

        else:

            service = return_to_automatic

        return execute_manual_operation(
            service,
            junction_id=junction_id,
            actor=request.user,
            **data,
        )
