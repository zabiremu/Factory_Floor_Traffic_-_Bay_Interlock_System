from collections.abc import Mapping

from django.db import transaction
from rest_framework import serializers

from .models import Junction, JunctionState


class JunctionStateSerializer(serializers.ModelSerializer):

    class Meta:

        model = JunctionState

        fields = [
            "desired_signals",
            "actual_signals",
            "mode",
            "transition_phase",
            "transition_target",
            "transition_started_at",
            "transition_deadline",
            "version",
            "updated_at",
        ]

        read_only_fields = fields


class JunctionSerializer(serializers.ModelSerializer):

    state = JunctionStateSerializer(
        read_only=True,
    )

    class Meta:

        model = Junction

        fields = [
            "id",
            "code",
            "name",
            "location",
            "is_active",
            "state",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "state",
            "created_at",
            "updated_at",
        ]

    def to_internal_value(self, data):

        if not isinstance(data, Mapping):

            raise serializers.ValidationError(
                "Expected a JSON object."
            )

        allowed_fields = {
            "code",
            "name",
            "location",
            "is_active",
        }

        unsupported = set(data.keys()) - allowed_fields

        if unsupported:

            raise serializers.ValidationError({
                field: ["Direct modification is not allowed."]
                for field in sorted(unsupported)
            })

        return super().to_internal_value(data)

    def validate(self, attrs):

        if self.instance is not None:

            if (
                "code" in attrs
                and attrs["code"] != self.instance.code
            ):

                raise serializers.ValidationError({
                    "code": "Junction code cannot be changed."
                })

            if (
                "is_active" in attrs
                and attrs["is_active"] != self.instance.is_active
            ):

                raise serializers.ValidationError({
                    "is_active": (
                        "Direct activation changes are not allowed."
                    )
                })

        return attrs

    @transaction.atomic
    def create(self, validated_data):

        junction = Junction.objects.create(
            **validated_data,
        )

        JunctionState.objects.create(
            junction=junction,
        )

        return junction

    @transaction.atomic
    def update(self, instance, validated_data):

        validated_data.pop("code", None)
        validated_data.pop("is_active", None)

        for field in ("name", "location"):

            if field in validated_data:

                setattr(
                    instance,
                    field,
                    validated_data[field],
                )

        instance.save(
            update_fields=[
                field
                for field in ("name", "location")
                if field in validated_data
            ] + ["updated_at"],
        )

        return instance
