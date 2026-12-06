from rest_framework import serializers

from .models import Controller, ControllerCommand


class ControllerSerializer(serializers.ModelSerializer):

    class Meta:
        model = Controller

        fields = (
            "id",
            "junction",
            "name",
            "status",
            "last_ack_at",
            "created_at",
            "updated_at",
        )

        read_only_fields = fields


class ControllerCommandSerializer(serializers.ModelSerializer):

    class Meta:
        model = ControllerCommand

        fields = (
            "id",
            "command_id",
            "controller",
            "command_type",
            "desired_state",
            "state_version",
            "status",
            "sent_at",
            "acknowledged_at",
            "response_message",
        )

        read_only_fields = fields


class ControllerAckSerializer(serializers.Serializer):

    command_id = serializers.UUIDField()

    confirmed_signals = serializers.DictField()


class ControllerNackSerializer(serializers.Serializer):

    command_id = serializers.UUIDField()

    reason = serializers.CharField(
        required=False,
        default="Controller rejected command.",
        max_length=255,
    )


class ControllerOfflineSerializer(serializers.Serializer):

    reason = serializers.CharField(
        required=False,
        default="Controller connection lost.",
        max_length=255,
    )


class RecoveryFeedbackSerializer(serializers.Serializer):

    confirmed_signals = serializers.DictField()

    expected_version = serializers.IntegerField(
        min_value=0,
    )


class RecoveryRequestSerializer(serializers.Serializer):

    expected_version = serializers.IntegerField(
        min_value=0,
    )
