from .command_serializers import StrictSerializer
from rest_framework import serializers


class ManualOverrideSerializer(StrictSerializer):

    target_phase = serializers.ChoiceField(
        choices=["NS", "EW"],
    )

    expected_version = serializers.IntegerField(
        min_value=0,
    )

    reason = serializers.CharField(
        max_length=255,
        allow_blank=False,
        trim_whitespace=True,
    )


class ReturnToAutomaticSerializer(StrictSerializer):

    expected_version = serializers.IntegerField(
        min_value=0,
    )

    reason = serializers.CharField(
        max_length=255,
        allow_blank=False,
        trim_whitespace=True,
    )

