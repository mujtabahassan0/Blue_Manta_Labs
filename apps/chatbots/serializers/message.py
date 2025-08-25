from rest_framework import serializers
from ..models.message import Message


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Message
        fields = ['id', 'conversation_id', 'sender', 'content', 'sent_at'] 