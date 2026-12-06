from django.core.exceptions import ObjectDoesNotExist
from django.db import OperationalError

from rest_framework import status, viewsets
from rest_framework.authentication import (
    BasicAuthentication,
    SessionAuthentication,
)
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import Controller, ControllerCommand

from .permissions import (
    IsTrustedController,
    IsOperator,
)

from .serializers import (
    ControllerSerializer,
    ControllerCommandSerializer,
    ControllerAckSerializer,
    ControllerNackSerializer,
    ControllerOfflineSerializer,
    RecoveryFeedbackSerializer,
    RecoveryRequestSerializer,
)

from apps.junctions.services.transition_coordinator import (
    process_controller_ack,
    ConcurrencyConflict,
    ControllerUnavailable,
    TransitionCoordinatorError,
)

from apps.junctions.services.signal_state_machine import (
    SignalStateMachineError,
)

from apps.junctions.services.safety_validator import (
    SignalSafetyError,
)

from apps.junctions.services.fault_handler import (
    process_controller_nack,
    FaultHandlingError,
)

from apps.junctions.services.controller_health import (
    mark_controller_offline,
)

from apps.junctions.services.recovery_service import (
    register_controller_reconnection,
    confirm_recovery_all_red,
    complete_recovery,
    RecoveryError,
)


def execute_service(service, **kwargs):
    """Translate domain results into HTTP responses."""

    try:
        result = service(**kwargs)

    except ObjectDoesNotExist:
        return Response(
            {"error": "Requested resource not found."},
            status=status.HTTP_404_NOT_FOUND,
        )

    except ConcurrencyConflict as exc:
        return Response(
            {
                "error": str(exc),
                "code": "CONCURRENCY_CONFLICT",
            },
            status=status.HTTP_409_CONFLICT,
        )

    except ControllerUnavailable as exc:
        return Response(
            {
                "error": str(exc),
                "code": "CONTROLLER_UNAVAILABLE",
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    except SignalSafetyError as exc:
        return Response(
            {
                "error": str(exc),
                "code": "UNSAFE_SIGNAL_CONFIGURATION",
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    except (
        TransitionCoordinatorError,
        SignalStateMachineError,
        FaultHandlingError,
        RecoveryError,
    ) as exc:
        return Response(
            {
                "error": str(exc),
                "code": "OPERATION_REJECTED",
            },
            status=status.HTTP_409_CONFLICT,
        )

    except OperationalError:
        return Response(
            {
                "error": "Database temporarily unavailable.",
                "code": "DATABASE_UNAVAILABLE",
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    result_status = result.get("status")

    if result_status in {
        "ACK_REJECTED",
        "IGNORED",
        "TIMEOUT",
    }:
        return Response(
            result,
            status=status.HTTP_409_CONFLICT,
        )

    return Response(
        result,
        status=status.HTTP_200_OK,
    )


class ControllerViewSet(viewsets.ReadOnlyModelViewSet):

    queryset = Controller.objects.select_related(
        "junction"
    ).order_by("id")

    serializer_class = ControllerSerializer

    authentication_classes = [
        BasicAuthentication,
        SessionAuthentication,
    ]

    permission_classes = [
        IsAuthenticated,
        IsOperator,
    ]

    def get_permissions(self):

        controller_actions = {
            "ack",
            "nack",
            "offline",
            "reconnect",
            "recovery_feedback",
        }

        if self.action in controller_actions:
            return [
                IsAuthenticated(),
                IsTrustedController(),
            ]

        if self.action == "commands":
            if IsTrustedController().has_permission(
                self.request, self
            ):
                return [
                    IsAuthenticated(),
                    IsTrustedController(),
                ]

        return super().get_permissions()

    @action(
        detail=True,
        methods=["get"],
        url_path="commands",
    )
    def commands(self, request, pk=None):

        controller = self.get_object()

        commands = ControllerCommand.objects.filter(
            controller=controller,
        ).order_by("-sent_at", "-pk")

        command_status = request.query_params.get("status")

        if command_status:
            valid_statuses = {
                value
                for value, label
                in ControllerCommand.CommandStatus.choices
            }

            if command_status not in valid_statuses:
                return Response(
                    {"error": "Invalid command status."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            commands = commands.filter(
                status=command_status,
            )

        page = self.paginate_queryset(commands)

        if page is not None:
            serializer = ControllerCommandSerializer(
                page,
                many=True,
            )

            return self.get_paginated_response(
                serializer.data
            )

        serializer = ControllerCommandSerializer(
            commands[:100],
            many=True,
        )

        return Response(serializer.data)

    @action(detail=True, methods=["post"])
    def ack(self, request, pk=None):

        controller = self.get_object()

        serializer = ControllerAckSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        return execute_service(
            process_controller_ack,
            controller_id=controller.pk,
            **serializer.validated_data,
        )

    @action(detail=True, methods=["post"])
    def nack(self, request, pk=None):

        controller = self.get_object()

        serializer = ControllerNackSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        return execute_service(
            process_controller_nack,
            controller_id=controller.pk,
            **serializer.validated_data,
        )

    @action(detail=True, methods=["post"])
    def offline(self, request, pk=None):

        controller = self.get_object()

        serializer = ControllerOfflineSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        return execute_service(
            mark_controller_offline,
            controller_id=controller.pk,
            **serializer.validated_data,
        )

    @action(detail=True, methods=["post"])
    def reconnect(self, request, pk=None):

        controller = self.get_object()

        return execute_service(
            register_controller_reconnection,
            controller_id=controller.pk,
        )

    @action(
        detail=True,
        methods=["post"],
        url_path="recovery-feedback",
    )
    def recovery_feedback(self, request, pk=None):

        controller = self.get_object()

        serializer = RecoveryFeedbackSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        return execute_service(
            confirm_recovery_all_red,
            controller_id=controller.pk,
            **serializer.validated_data,
        )

    @action(detail=True, methods=["post"])
    def recover(self, request, pk=None):

        controller = self.get_object()

        serializer = RecoveryRequestSerializer(
            data=request.data,
        )

        serializer.is_valid(raise_exception=True)

        return execute_service(
            complete_recovery,
            junction_id=controller.junction_id,
            **serializer.validated_data,
        )
