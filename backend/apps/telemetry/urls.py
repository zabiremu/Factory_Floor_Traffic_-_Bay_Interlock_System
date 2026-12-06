from django.urls import path

from apps.telemetry.views import create_telemetry_event


urlpatterns = [
    path(
        "telemetry/events/",
        create_telemetry_event,
        name="create-telemetry-event",
    ),
]