from rest_framework import serializers

from apps.telemetry.models import VehicleEvent, VehicleQueue


class VehicleQueueMonitoringSerializer(serializers.ModelSerializer):
    class Meta:
        model = VehicleQueue
        fields = "__all__"


class VehicleEventMonitoringSerializer(serializers.ModelSerializer):
    class Meta:
        model = VehicleEvent
        fields = "__all__"
