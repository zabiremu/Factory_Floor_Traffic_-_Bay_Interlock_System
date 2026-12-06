from rest_framework import serializers

from .models import AuditLog


class AuditLogSerializer(serializers.ModelSerializer):

    junction_code = serializers.CharField(
        source="junction.code",
        read_only=True,
        allow_null=True,
    )

    class Meta:

        model = AuditLog

        fields = [
            "id",
            "junction",
            "junction_code",
            "event_type",
            "source",
            "severity",
            "description",
            "payload",
            "created_at",
        ]

        read_only_fields = fields
