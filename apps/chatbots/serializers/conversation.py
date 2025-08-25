from rest_framework import serializers
from ..models.conversation import Conversation
from ..models.message import Message
from ..models.visitor import Visitor


class ConversationSerializer(serializers.ModelSerializer):
    chatbot_name = serializers.CharField(source='chatbot_id.name', read_only=True)
    visitor_name = serializers.SerializerMethodField()
    visitor_email = serializers.SerializerMethodField()
    message_count = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    status_display = serializers.SerializerMethodField()
    status_color = serializers.SerializerMethodField()
    
    class Meta:
        model = Conversation
        fields = [
            'id',
            'chatbot_id',
            'chatbot_name',
            'visitor_id',
            'visitor_name',
            'visitor_email',
            'started_at',
            'ended_at',
            'message_count',
            'last_message',
            'status',
            'status_display',
            'status_color'
        ]
        read_only_fields = ('id', 'started_at', 'ended_at')
    
    def get_visitor_name(self, obj):
        try:
            visitor = Visitor.objects.get(anon_id=obj.visitor_id)
            return visitor.name
        except Visitor.DoesNotExist:
            return None
    
    def get_visitor_email(self, obj):
        try:
            visitor = Visitor.objects.get(anon_id=obj.visitor_id)
            return visitor.email
        except Visitor.DoesNotExist:
            return None
    
    def get_message_count(self, obj):
        return Message.objects.filter(conversation_id=obj).count()
    
    def get_last_message(self, obj):
        last_message = Message.objects.filter(conversation_id=obj).order_by('-sent_at').first()
        if last_message:
            return {
                'content': last_message.content,
                'sender': last_message.sender,
                'sent_at': last_message.sent_at
            }
        return None
    
    def get_status_display(self, obj):
        from ..utils import get_status_display_name
        return get_status_display_name(obj.status)
    
    def get_status_color(self, obj):
        from ..utils import get_status_color
        return get_status_color(obj.status) 