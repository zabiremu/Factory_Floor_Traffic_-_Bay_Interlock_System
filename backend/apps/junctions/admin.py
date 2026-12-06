from django.contrib import admin

from .models import Junction, JunctionState


class JunctionStateInline(admin.StackedInline):

    model = JunctionState

    extra = 0

    can_delete = False

    readonly_fields = (
        "desired_signals",
        "actual_signals",
        "mode",
        "transition_phase",
        "transition_target",
        "transition_started_at",
        "transition_deadline",
        "version",
        "updated_at",
    )

    def has_add_permission(self, request, obj=None):

        return False

    def has_change_permission(self, request, obj=None):

        return False

    def has_delete_permission(self, request, obj=None):

        return False


@admin.register(Junction)
class JunctionAdmin(admin.ModelAdmin):

    list_display = (
        "code",
        "name",
        "location",
        "is_active",
    )

    list_filter = (
        "is_active",
    )

    search_fields = (
        "code",
        "name",
    )

    inlines = [
        JunctionStateInline,
    ]

    actions = None

    def get_readonly_fields(self, request, obj=None):

        if obj is not None:

            return (
                "code",
                "is_active",
                "created_at",
                "updated_at",
            )

        return (
            "created_at",
            "updated_at",
        )

    def save_model(self, request, obj, form, change):

        super().save_model(
            request,
            obj,
            form,
            change,
        )

        if not change:

            JunctionState.objects.get_or_create(
                junction=obj,
            )

    def has_delete_permission(self, request, obj=None):

        return False
