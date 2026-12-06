from rest_framework import serializers

from .models import AuditLog


class AuditLogFilterSerializer(serializers.Serializer):

    junction = serializers.IntegerField(
        min_value=1,
        required=False,
    )

    severity = serializers.ChoiceField(
        choices=AuditLog.Severity.choices,
        required=False,
    )

    event_type = serializers.CharField(
        max_length=100,
        required=False,
    )

    source = serializers.CharField(
        max_length=100,
        required=False,
    )

    date_from = serializers.DateTimeField(
        required=False,
    )

    date_to = serializers.DateTimeField(
        required=False,
    )

    def validate(self, attrs):

        date_from = attrs.get("date_from")
        date_to = attrs.get("date_to")

        if (
            date_from is not None
            and date_to is not None
            and date_from > date_to
        ):
            raise serializers.ValidationError(
                "date_from must not be later than date_to."
            )

        return attrs
