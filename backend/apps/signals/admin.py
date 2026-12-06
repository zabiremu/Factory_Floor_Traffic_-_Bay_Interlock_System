
from django.contrib import admin
from .models import SignalState


@admin.register(SignalState)
class SignalStateAdmin(admin.ModelAdmin):

    list_display = (
        "junction",
        "mode",
        "transition_phase",
        "version",
        "updated_at",
    )

    list_filter = (
        "mode",
        "transition_phase",
    )

    readonly_fields = (
        "created_at",
        "updated_at",
    )
