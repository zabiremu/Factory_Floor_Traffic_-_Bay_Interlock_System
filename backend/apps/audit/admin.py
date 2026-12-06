from django.contrib import admin
from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = (
        "event_type",
        "junction",
        "source",
        "severity",
        "created_at",
    )

    list_filter = ("event_type", "severity", "source")
    search_fields = ("event_type", "description")
    readonly_fields = (
        "junction",
        "event_type",
        "source",
        "severity",
        "description",
        "payload",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False