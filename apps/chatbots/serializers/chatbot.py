from rest_framework import serializers
from ..models.chatbot import Chatbot
from apps.accounts.serializers.organization_serializers import OrganizationSerializer


class ChatbotSerializer(serializers.ModelSerializer):
    organization = OrganizationSerializer(read_only=True)
    
    class Meta:
        model = Chatbot
        fields = (
            'id',
            'organization',
            'name',
            'logo',
            'system_prompt',
            'text_prompt',
            'header_color',
            'user_message_bubble_color',
            'bot_message_bubble_color',
            'user_text_color',
            'bot_text_color',
            'send_button_color',
            'image',
            'created_at',
            'updated_at',
        )
        read_only_fields = ('id', 'created_at', 'updated_at')


class ChatbotCreateSerializer(serializers.ModelSerializer):
    tp_es = serializers.CharField(required=False, allow_blank=True, write_only=True)
    tp_eng = serializers.CharField(required=False, allow_blank=True, write_only=True)
    
    class Meta:
        model = Chatbot
        fields = (
            'id',
            'name',
            'logo',
            'system_prompt',
            'text_prompt',
            'tp_es',
            'tp_eng',
            'header_color',
            'user_message_bubble_color',
            'bot_message_bubble_color',
            'user_text_color',
            'bot_text_color',
            'send_button_color',
            'image',
        )

    def validate(self, data):
        tp_es = None
        tp_eng = None
        
        if 'tp_es' in data:
            tp_es = data.get('tp_es')
        if 'tp_eng' in data:
            tp_eng = data.get('tp_eng')
            
        if 'text_prompt_es' in data:
            tp_es = data.get('text_prompt_es')
        if 'text_prompt_en' in data:
            tp_eng = data.get('text_prompt_en')
            
        if 'text_prompt' in data and isinstance(data['text_prompt'], dict):
            nested_prompt = data['text_prompt']
            if 'text_prompt_es' in nested_prompt:
                tp_es = nested_prompt.get('text_prompt_es')
            if 'text_prompt_en' in nested_prompt:
                tp_eng = nested_prompt.get('text_prompt_en')
        
        text_prompt_json = {}
        if tp_es and tp_es.strip():
            text_prompt_json['tp_es'] = tp_es.strip()
        if tp_eng and tp_eng.strip():
            text_prompt_json['tp_eng'] = tp_eng.strip()
        
        if text_prompt_json:
            data['text_prompt'] = text_prompt_json
        else:
            data['text_prompt'] = None
            
        data.pop('tp_es', None)
        data.pop('tp_eng', None)
        data.pop('text_prompt_es', None)
        data.pop('text_prompt_en', None)
        
        return data

    def create(self, validated_data):
        organization = self.context['request'].user
        validated_data['organization'] = organization
        
        chatbot = super().create(validated_data)
        
        return chatbot


class ChatbotUpdateSerializer(serializers.ModelSerializer):
    tp_es = serializers.CharField(required=False, allow_blank=True, write_only=True)
    tp_eng = serializers.CharField(required=False, allow_blank=True, write_only=True)
    
    class Meta:
        model = Chatbot
        fields = (
            'name',
            'logo',
            'system_prompt',
            'text_prompt',
            'tp_es',
            'tp_eng',
            'header_color',
            'user_message_bubble_color',
            'bot_message_bubble_color',
            'user_text_color',
            'bot_text_color',
            'send_button_color',
            'image'
        )

    def validate(self, data):
        tp_es = data.get('tp_es')
        tp_eng = data.get('tp_eng')
        
        if 'tp_es' in data or 'tp_eng' in data:
            current_text_prompt = getattr(self.instance, 'text_prompt', {}) or {}
            
            if 'tp_es' in data:
                if tp_es and tp_es.strip():
                    current_text_prompt['tp_es'] = tp_es.strip()
                else:
                    current_text_prompt.pop('tp_es', None)
                    
            if 'tp_eng' in data:
                if tp_eng and tp_eng.strip():
                    current_text_prompt['tp_eng'] = tp_eng.strip()
                else:
                    current_text_prompt.pop('tp_eng', None)
            
            data['text_prompt'] = current_text_prompt if current_text_prompt else None
        
        data.pop('tp_es', None)
        data.pop('tp_eng', None)
        
        return data

    def update(self, instance, validated_data):
        return super().update(instance, validated_data)


class ChatRequestSerializer(serializers.Serializer):
    message = serializers.CharField(max_length=1000, required=False, allow_blank=True)
    visitor_id = serializers.CharField(max_length=255, required=False, allow_blank=True) 