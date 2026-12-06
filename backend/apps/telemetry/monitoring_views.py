from rest_framework.generics import ListAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.pagination import PageNumberPagination
from rest_framework.exceptions import ValidationError

from apps.telemetry.models import VehicleEvent, VehicleQueue
from apps.telemetry.monitoring_serializers import (
    VehicleEventMonitoringSerializer,
    VehicleQueueMonitoringSerializer,
)


def filter_by_junction(queryset, request):
    junction = request.query_params.get("junction")

    if junction:
        try:
            junction_id = int(junction)

            if junction_id <= 0:
                raise ValueError

        except ValueError:
            raise ValidationError({
                "junction": "A positive integer is required."
            })

        queryset = queryset.filter(junction_id=junction_id)

    return queryset


class TelemetryPagination(PageNumberPagination):
    page_size = 50
    page_size_query_param = "page_size"
    max_page_size = 200


class VehicleQueueMonitoringView(ListAPIView):
    serializer_class = VehicleQueueMonitoringSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = None

    def get_queryset(self):
        queryset = VehicleQueue.objects.filter(
            is_waiting=True
        ).order_by("-priority", "pk")

        return filter_by_junction(queryset, self.request)


class VehicleEventMonitoringView(ListAPIView):
    serializer_class = VehicleEventMonitoringSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = TelemetryPagination

    def get_queryset(self):
        queryset = VehicleEvent.objects.all().order_by(
            "-timestamp", "-pk"
        )

        return filter_by_junction(queryset, self.request)
