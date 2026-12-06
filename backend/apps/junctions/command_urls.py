from django.urls import path

from .command_views import JunctionCommandAPIView


urlpatterns = [

    path(
        "junctions/<int:junction_id>/commands/",
        JunctionCommandAPIView.as_view(),
        name="junction-command",
    ),

]
