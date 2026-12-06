
from django.urls import path

from . import views


urlpatterns = [
    path(
        "",
        views.api_status,
        name="api-status",
    ),

    path(
        "junctions/",
        views.JunctionListCreateAPIView.as_view(),
        name="junction-list-create",
    ),

    path(
        "junctions/<int:pk>/",
        views.JunctionDetailAPIView.as_view(),
        name="junction-detail",
    ),
]
