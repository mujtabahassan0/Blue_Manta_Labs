from rest_framework import serializers
from ..models.integration import Integration


class IntegrationSerializer(serializers.ModelSerializer):
    config_blob = serializers.JSONField(required=False)  # Now writable

    class Meta:
        model = Integration
        fields = (
            "id",
            "organization",
            "provider",
            "connected_at",
            "expires_at",
            "is_active",
            "config_blob",
        )
        read_only_fields = (
            "id",
            "connected_at",
            "expires_at",
            "organization",
            "provider",
        ) 