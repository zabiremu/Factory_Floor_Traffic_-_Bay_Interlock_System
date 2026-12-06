
from rest_framework import serializers

from apps.junctions.models import Junction
from apps.telemetry.models import VehicleEvent


class VehicleEventSerializer(serializers.ModelSerializer):

    event_id = serializers.UUIDField(required=True)

    junction = serializers.PrimaryKeyRelatedField(
        queryset=Junction.objects.all()
    )

    event_type = serializers.ChoiceField(
        choices=[
            ("ARRIVED", "Arrived"),
            ("CLEARED", "Cleared"),
        ]
    )

    vehicle_type = serializers.ChoiceField(
        choices=VehicleEvent.VehicleType.choices
    )

    direction = serializers.ChoiceField(
        choices=[
            ("NORTH", "North"),
            ("SOUTH", "South"),
            ("EAST", "East"),
            ("WEST", "West"),
        ]
    )

    class Meta:
        model = VehicleEvent
        fields = [
            "id",
            "event_id",
            "junction",
            "vehicle_id",
            "vehicle_type",
            "event_type",
            "direction",
            "sequence_no",
            "timestamp",
            "received_at",
        ]
        read_only_fields = ["id", "received_at"]

    def validate_vehicle_id(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Vehicle ID cannot be empty."
            )

        return value

    def validate_sequence_no(self, value):
        if value <= 0:
            raise serializers.ValidationError(
                "Sequence number must be greater than zero."
            )

        return value

    def create(self, validated_data):

        event_type_mapping = {
            "ARRIVED": VehicleEvent.EventType.VEHICLE_ARRIVED,
            "CLEARED": VehicleEvent.EventType.VEHICLE_CLEARED,
        }

        validated_data["event_type"] = event_type_mapping[
            validated_data["event_type"]
        ]

        return VehicleEvent.objects.create(**validated_data)
