from django.contrib import admin
from django.urls import path, include


urlpatterns = [
    path("admin/", admin.site.urls),

    path("api/", include("apps.junctions.urls")),

    path("api/", include("apps.telemetry.urls")),

    path("api/telemetry-monitoring/", include("apps.telemetry.monitoring_urls")),		
]
    urlpatterns += [
        path("api/", include("apps.controllers.urls")),
    ]

urlpatterns += [
    path("api/", include("apps.junctions.manual_urls")),
]

urlpatterns += [
    path("api/", include("apps.audit.urls")),
]

urlpatterns += [
    path("api/", include("apps.junctions.command_urls")),
]

