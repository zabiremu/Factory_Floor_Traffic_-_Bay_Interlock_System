from collections.abc import Mapping

from rest_framework import serializers


class StrictSerializer(serializers.Serializer):

    def to_internal_value(self, data):

        if not isinstance(data, Mapping):
            raise serializers.ValidationError(
                "Expected a JSON object."
            )

        unknown_fields = (
            set(data.keys()) - set(self.fields.keys())
        )

        if unknown_fields:

            raise serializers.ValidationError({
                field: ["Unsupported field."]
                for field in sorted(unknown_fields)
            })

        return super().to_internal_value(data)


class JunctionCommandSerializer(StrictSerializer):

    command_type = serializers.ChoiceField(
        choices=[
            "MANUAL_GREEN_REQUEST",
            "RETURN_TO_AUTOMATIC",
        ],
    )

    target_phase = serializers.ChoiceField(
        choices=["NS", "EW"],
        required=False,
    )

    expected_version = serializers.IntegerField(
        min_value=0,
    )

    reason = serializers.CharField(
        max_length=255,
        allow_blank=False,
        trim_whitespace=True,
    )

    def validate(self, attrs):

        command_type = attrs["command_type"]

        if command_type == "MANUAL_GREEN_REQUEST":

            if "target_phase" not in attrs:

                raise serializers.ValidationError({
                    "target_phase": (
                        "Required for MANUAL_GREEN_REQUEST."
                    )
                })

        elif command_type == "RETURN_TO_AUTOMATIC":

            if "target_phase" in attrs:

                raise serializers.ValidationError({
                    "target_phase": (
                        "Not allowed for RETURN_TO_AUTOMATIC."
                    )
                })

        return attrs
