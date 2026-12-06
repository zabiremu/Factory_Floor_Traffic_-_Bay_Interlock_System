from django.urls import path

from .manual_views import (
    ManualOverrideAPIView,
    ReturnToAutomaticAPIView,
)


urlpatterns = [
    path(
        "junctions/<int:junction_id>/manual-override/",
        ManualOverrideAPIView.as_view(),
        name="junction-manual-override",
    ),

    path(
        "junctions/<int:junction_id>/return-to-automatic/",
        ReturnToAutomaticAPIView.as_view(),
        name="junction-return-to-automatic",
    ),
]
