from rest_framework import serializers
from ..models.outbound_event import OutboundEvent


class OutboundEventSerializer(serializers.ModelSerializer):
    class Meta:
        model = OutboundEvent
        fields = [
            "id",
            "organization",
            "integration",
            "event_type",
            "payload_json",
            "status",
            "attempts",
            "last_attempt_at",
            "last_error",
            "response_code",
            "response_body",
            "next_retry_at",
            "created_at",
        ]
        read_only_fields = fields 