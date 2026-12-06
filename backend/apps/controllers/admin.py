from django.contrib import admin

from .models import Controller, ControllerCommand


@admin.register(Controller)
class ControllerAdmin(admin.ModelAdmin):

    list_display = (
        "id",
        "name",
        "junction",
        "status",
        "last_ack_at",
    )

    list_filter = (
        "status",
    )

    search_fields = (
        "name",
        "junction__code",
    )

    actions = None

    def get_readonly_fields(self, request, obj=None):

        fields = [
            "status",
            "last_ack_at",
            "created_at",
            "updated_at",
        ]

        if obj is not None:

            fields.append("junction")

        return fields

    def has_delete_permission(self, request, obj=None):

        return False


@admin.register(ControllerCommand)
class ControllerCommandAdmin(admin.ModelAdmin):

    list_display = (
        "command_id",
        "controller",
        "command_type",
        "status",
        "state_version",
        "sent_at",
        "acknowledged_at",
    )

    list_filter = (
        "status",
        "command_type",
    )

    search_fields = (
        "command_id",
        "controller__name",
    )

    readonly_fields = tuple(
        field.name
        for field in ControllerCommand._meta.fields
    )

    ordering = (
        "-sent_at",
    )

    actions = None

    def has_add_permission(self, request):

        return False

    def has_change_permission(self, request, obj=None):

        return False

    def has_delete_permission(self, request, obj=None):

        return False
