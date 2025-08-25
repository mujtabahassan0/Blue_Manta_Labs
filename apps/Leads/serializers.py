from rest_framework import serializers
from .models import Lead


class LeadSerializer(serializers.ModelSerializer):
    chatbot = serializers.PrimaryKeyRelatedField(read_only=True)
    organization = serializers.PrimaryKeyRelatedField(read_only=True)
    
    class Meta:
        model = Lead
        fields = [
            'id', 'organization', 'chatbot', 'visitor', 'name', 'email', 'phone', 
            'company', 'message', 'status', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']