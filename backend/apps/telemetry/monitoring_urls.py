from django.urls import path

from apps.telemetry.monitoring_views import (
    VehicleQueueMonitoringView,
    VehicleEventMonitoringView,
)

urlpatterns = [
    path(
        "queue/",
        VehicleQueueMonitoringView.as_view(),
        name="vehicle-queue-monitoring",
    ),
    path(
        "events/",
        VehicleEventMonitoringView.as_view(),
        name="vehicle-event-monitoring",
    ),
]
