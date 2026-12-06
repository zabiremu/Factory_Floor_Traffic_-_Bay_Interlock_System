from django.contrib import admin
from .models import Controller, ControllerCommand


@admin.register(Controller)
class ControllerAdmin(admin.ModelAdmin):
    list_display = ("name", "junction", "status", "last_ack_at")
    list_filter = ("status",)
    search_fields = ("name",)


@admin.register(ControllerCommand)
class ControllerCommandAdmin(admin.ModelAdmin):
    list_display = (
        "command_id",
        "controller",
        "command_type",
        "status",
        "sent_at",
    )

    list_filter = ("status", "command_type")
    readonly_fields = (
        "command_id",
        "sent_at",
        "acknowledged_at",
    )