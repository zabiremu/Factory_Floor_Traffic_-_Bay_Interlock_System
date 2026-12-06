from django.contrib import admin
from .models import VehicleEvent, VehicleQueue


@admin.register(VehicleEvent)
class VehicleEventAdmin(admin.ModelAdmin):
    list_display = (
        "event_id",
        "junction",
        "vehicle_id",
        "vehicle_type",
        "event_type",
        "direction",
        "sequence_no",
        "timestamp",
    )

    list_filter = ("event_type", "vehicle_type", "direction")
    search_fields = ("vehicle_id", "event_id")
    readonly_fields = ("event_id", "received_at")


@admin.register(VehicleQueue)
class VehicleQueueAdmin(admin.ModelAdmin):
    list_display = (
        "vehicle_id",
        "junction",
        "vehicle_type",
        "direction",
        "priority",
        "is_waiting",
    )

    list_filter = ("vehicle_type", "direction", "is_waiting")
    search_fields = ("vehicle_id",)