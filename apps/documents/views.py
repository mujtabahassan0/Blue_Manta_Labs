from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from apps.accounts.permissions import IsOrganizationOrPlatformAdmin
from apps.accounts.utils import get_organization_from_request
from apps.chatbots.models.chatbot import Chatbot
from apps.chatbots.serializers.chatbot import ChatbotSerializer


class DocumentViewSet(viewsets.ViewSet):
    permission_classes = [IsOrganizationOrPlatformAdmin]

    @action(detail=False, methods=['get'], url_path='chatbot-logos')
    def get_chatbot_logos(self, request):
        organization, error_response = get_organization_from_request(request)
        if error_response:
            return error_response

        try:
            chatbots = Chatbot.objects.filter(
                organization=organization
            ).exclude(logo__isnull=True).exclude(logo__exact='').order_by('-created_at')
            
            chatbot_name = request.query_params.get('name')
            if chatbot_name:
                chatbots = chatbots.filter(name__icontains=chatbot_name)
            
            serializer = ChatbotSerializer(chatbots, many=True, context={'request': request})
            
            logos_data = []
            for chatbot_data in serializer.data:
                if chatbot_data.get('logo'):
                    logos_data.append({
                        'chatbot_id': chatbot_data['id'],
                        'chatbot_name': chatbot_data['name'],
                        'logo_url': chatbot_data['logo'],
                        'created_at': chatbot_data['created_at'],
                        'updated_at': chatbot_data['updated_at']
                    })
            
            return Response({
                'organization': {
                    'id': organization.id,
                    'name': f"{organization.first_name} {organization.last_name}",
                    'contact_email': organization.contact_email
                },
                'chatbot_logos': logos_data,
                'total_count': len(logos_data)
            })
            
        except Exception as e:
            return Response(
                {'error': f'Failed to fetch chatbot logos: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['get'], url_path='organization-logo')
    def get_organization_logo(self, request):
        organization, error_response = get_organization_from_request(request)
        if error_response:
            return error_response

        try:
            if organization.logo:
                logo_data = {
                    'organization_id': organization.id,
                    'organization_name': f"{organization.first_name} {organization.last_name}",
                    'contact_email': organization.contact_email,
                    'logo_url': organization.logo.url,
                    'created_at': organization.created_at,
                    'updated_at': organization.updated_at,
                    'has_logo': True
                }
            else:
                logo_data = {
                    'organization_id': organization.id,
                    'organization_name': f"{organization.first_name} {organization.last_name}",
                    'contact_email': organization.contact_email,
                    'logo_url': None,
                    'created_at': organization.created_at,
                    'updated_at': organization.updated_at,
                    'has_logo': False
                }
            
            return Response({
                'organization': {
                    'id': organization.id,
                    'name': f"{organization.first_name} {organization.last_name}",
                    'contact_email': organization.contact_email
                },
                'organization_logo': logo_data
            })
            
        except Exception as e:
            return Response(
                {'error': f'Failed to fetch organization logo: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
