
from django.db import transaction
from rest_framework import serializers

from .models import Junction, JunctionState


class JunctionSerializer(serializers.ModelSerializer):

    class Meta:
        model = Junction
        fields = [
            "id",
            "code",
            "name",
            "location",
            "is_active",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
        ]

    @transaction.atomic
    def create(self, validated_data):

        # Create Junction
        junction = Junction.objects.create(**validated_data)

        # Automatically create initial Junction State
        JunctionState.objects.create(junction=junction)

        return junction
