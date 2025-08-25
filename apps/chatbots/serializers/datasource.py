from rest_framework import serializers
from ..models.datasource import DataSource


class DataSourceSerializer(serializers.ModelSerializer):
    chatbot_name = serializers.CharField(source='chatbot_id.name', read_only=True)
    file_url = serializers.SerializerMethodField()
    file_name = serializers.SerializerMethodField()
    
    class Meta:
        model = DataSource
        fields = [
            'id',
            'chatbot_id',
            'chatbot_name',
            'source_type',
            'content',
            'file',
            'file_url',
            'file_name',
            'last_synced_at'
        ]
        read_only_fields = ['id', 'last_synced_at']
    
    def get_file_url(self, obj):
        if obj.file:
            return obj.file.url
        return None
    
    def get_file_name(self, obj):
        if obj.file:
            return obj.file.name.split('/')[-1]
        return None


class DataSourceCreateSerializer(serializers.ModelSerializer):
    content = serializers.CharField(required=False, allow_blank=True)
    source_type = serializers.CharField(read_only=True)
    
    class Meta:
        model = DataSource
        fields = [
            'chatbot_id',
            'source_type',
            'file_name',
            'content',
            'file'
        ]
    
    def validate(self, data):
        chatbot = data.get('chatbot_id')
        content = data.get('content')
        file = data.get('file')
        request = self.context.get('request')
        
        if request and hasattr(request, 'user'):
            if hasattr(request.user, 'id') and chatbot.organization != request.user:
                raise serializers.ValidationError("You can only add data sources to your own chatbots.")
        
        if file:
            import os
            file_extension = os.path.splitext(file.name)[1].lower().lstrip('.')
            
            supported_extensions = ['pdf', 'docx', 'txt', 'csv', 'xlsx', 'xls']
            if file_extension not in supported_extensions:
                raise serializers.ValidationError(f"Unsupported file type: {file_extension}. Supported types: {', '.join(supported_extensions)}")
            
            data['source_type'] = file_extension
            
            if content:
                raise serializers.ValidationError(f"Content should not be provided for {file_extension} source type")
        else:
            if not content:
                raise serializers.ValidationError("Either file upload or content is required")
        
        return data
    
    def create(self, validated_data):
        if validated_data.get('file') and validated_data.get('source_type') in ['pdf', 'docx', 'txt', 'csv', 'xlsx', 'xls']:
            validated_data['content'] = validated_data['file'].name
            validated_data['file_name'] = validated_data['file'].name
        return super().create(validated_data) 