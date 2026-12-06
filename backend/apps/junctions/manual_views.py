import logging

from django.core.exceptions import ObjectDoesNotExist
from django.db import OperationalError

from rest_framework import status
from rest_framework.authentication import (
    BasicAuthentication,
    SessionAuthentication,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .manual_permissions import IsManualOperator

from .manual_serializers import (
    ManualOverrideSerializer,
    ReturnToAutomaticSerializer,
)

from .services.manual_override_service import (
    request_manual_override,
    return_to_automatic,
    ManualOverrideError,
)

from .services.transition_coordinator import (
    ConcurrencyConflict,
    ControllerUnavailable,
    TransitionCoordinatorError,
)

from .services.signal_state_machine import (
    SignalStateMachineError,
)

from .services.safety_validator import SignalSafetyError

from .services.scheduling_engine import SchedulingError


logger = logging.getLogger(__name__)


def error_response(code, message, http_status):

    return Response(
        {
            "status": "ERROR",
            "code": code,
            "message": message,
        },
        status=http_status,
    )


def execute_manual_operation(service, **kwargs):

    try:

        result = service(**kwargs)

    except ObjectDoesNotExist:

        return error_response(
            "JUNCTION_NOT_FOUND",
            "Junction or junction state not found.",
            status.HTTP_404_NOT_FOUND,
        )

    except ConcurrencyConflict as exc:

        return error_response(
            "CONCURRENCY_CONFLICT",
            str(exc),
            status.HTTP_409_CONFLICT,
        )

    except ControllerUnavailable as exc:

        return error_response(
            "CONTROLLER_UNAVAILABLE",
            str(exc),
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    except (
        ManualOverrideError,
        TransitionCoordinatorError,
        SignalStateMachineError,
    ) as exc:

        return error_response(
            "OPERATION_REJECTED",
            str(exc),
            status.HTTP_409_CONFLICT,
        )

    except (SignalSafetyError, SchedulingError):

        logger.exception(
            "Manual operation blocked by invalid internal state."
        )

        return error_response(
            "SAFETY_VALIDATION_FAILED",
            "Internal safety validation failed.",
            status.HTTP_409_CONFLICT,
        )

    except OperationalError:

        logger.exception(
            "Database error during manual operation."
        )

        return error_response(
            "DATABASE_UNAVAILABLE",
            "Database temporarily unavailable. Reload and retry.",
            status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    response_status = (
        status.HTTP_202_ACCEPTED
        if result["status"] == "TRANSITION_REQUESTED"
        else status.HTTP_200_OK
    )

    return Response(
        result,
        status=response_status,
    )


class ManualOverrideAPIView(APIView):

    authentication_classes = [
        BasicAuthentication,
        SessionAuthentication,
    ]

    permission_classes = [
        IsAuthenticated,
        IsManualOperator,
    ]

    def post(self, request, junction_id):

        serializer = ManualOverrideSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        return execute_manual_operation(
            request_manual_override,
            junction_id=junction_id,
            actor=request.user,
            **serializer.validated_data,
        )


class ReturnToAutomaticAPIView(APIView):

    authentication_classes = [
        BasicAuthentication,
        SessionAuthentication,
    ]

    permission_classes = [
        IsAuthenticated,
        IsManualOperator,
    ]

    def post(self, request, junction_id):

        serializer = ReturnToAutomaticSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        return execute_manual_operation(
            return_to_automatic,
            junction_id=junction_id,
            actor=request.user,
            **serializer.validated_data,
        )
