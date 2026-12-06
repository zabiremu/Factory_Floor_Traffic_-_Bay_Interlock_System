from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):

    list_display = [
        "id",
        "junction",
        "event_type",
        "source",
        "severity",
        "created_at",
    ]

    list_filter = [
        "severity",
        "event_type",
        "source",
        "created_at",
    ]

    search_fields = [
        "event_type",
        "source",
        "description",
        "junction__code",
    ]

    readonly_fields = [
        "id",
        "junction",
        "event_type",
        "source",
        "severity",
        "description",
        "payload",
        "created_at",
    ]

    ordering = [
        "-created_at",
        "-pk",
    ]

    list_per_page = 50

    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
