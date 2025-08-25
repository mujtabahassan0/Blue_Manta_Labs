from rest_framework import viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.decorators import action
from django.db.models import Q

from apps.accounts.permissions import IsOrganizationOrPlatformAdmin
from apps.accounts.utils import get_organization_from_request

from ..models.conversation import Conversation, Conversation_Status_Choices
from ..models.message import Message, Sender_Choices
from ..models.visitor import Visitor
from ..models.chatbot import Chatbot
from ..serializers.conversation import ConversationSerializer
from ..serializers.message import MessageSerializer

import logging

logger = logging.getLogger(__name__)


class ConversationViewSet(viewsets.ViewSet):
    permission_classes = [IsOrganizationOrPlatformAdmin]

    def list(self, request):
        organization, error_response = get_organization_from_request(request)
        if error_response:
            return error_response
        conversations = Conversation.objects.filter(
            chatbot_id__organization=organization
        ).select_related('chatbot_id').order_by('-started_at')
        search_by = request.query_params.get('search_by')

        if search_by:
            visitor_ids = list(
                Visitor.objects.filter(
                    Q(name__icontains=search_by) | Q(email__icontains=search_by)
                ).values_list("anon_id", flat=True)
            )
            chatbot_ids = list(
                Chatbot.objects.filter(
                    name__icontains=search_by, organization=organization
                ).values_list("id", flat=True)
            )
            message_conversation_ids = list(
                Message.objects.filter(content__icontains=search_by).values_list(
                    "conversation_id", flat=True
                )
            )
            q_filter = (
                Q(visitor_id__in=visitor_ids)
                | Q(chatbot_id__in=chatbot_ids)
                | Q(id__in=message_conversation_ids)
            )
            conversations = conversations.filter(q_filter)
        chatbot_id = request.query_params.get('chatbot_id')
        if chatbot_id:
            conversations = conversations.filter(chatbot_id=chatbot_id)
        status_names = request.query_params.get('status_names')
        if status_names:
            status_list = [s.strip() for s in status_names.split(",") if s.strip()]
            if status_list:
                conversations = conversations.filter(status__in=status_list)
        start_date = request.query_params.get('start_date')
        end_date = request.query_params.get('end_date')
        if start_date:
            conversations = conversations.filter(started_at__gte=start_date)
        if end_date:
            conversations = conversations.filter(started_at__lte=end_date)
        page_size = int(request.query_params.get('page_size', 20))
        page = int(request.query_params.get('page', 1))
        start = (page - 1) * page_size
        end = start + page_size
        total_count = conversations.count()
        paginated_conversations = conversations[start:end]
        self._update_conversation_statuses(paginated_conversations)
        serializer = ConversationSerializer(paginated_conversations, many=True)
        return Response({
            'conversations': serializer.data,
            'total_count': total_count,
            'page': page,
            'page_size': page_size,
            'total_pages': (total_count + page_size - 1) // page_size
        })

    def retrieve(self, request, pk=None):
        try:
            conversation = Conversation.objects.get(id=pk)
            permission = IsOrganizationOrPlatformAdmin()
            if not permission.has_object_permission(request, self, conversation):
                return Response({'error': 'You do not have permission to access this conversation'}, status=status.HTTP_403_FORBIDDEN)
        except Conversation.DoesNotExist:
            return Response({'error': 'Conversation not found'}, status=status.HTTP_404_NOT_FOUND)
        serializer = ConversationSerializer(conversation)
        return Response(serializer.data)

    @action(detail=True, methods=['get'], url_path='messages')
    def messages(self, request, pk=None):
        try:
            conversation = Conversation.objects.get(id=pk)
            permission = IsOrganizationOrPlatformAdmin()
            if not permission.has_object_permission(request, self, conversation):
                return Response({'error': 'You do not have permission to access this conversation'}, status=status.HTTP_403_FORBIDDEN)
        except Conversation.DoesNotExist:
            return Response({'error': 'Conversation not found'}, status=status.HTTP_404_NOT_FOUND)
        messages = Message.objects.filter(conversation_id=conversation).order_by('sent_at')
        serializer = MessageSerializer(messages, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'], url_path='conversation-statuses')
    def statuses(self, request):
        statuses = [
            {"value": choice.value, "label": choice.label}
            for choice in Conversation_Status_Choices
        ]
        return Response(statuses)

    @action(detail=False, methods=['get'], url_path='visitor-messages', permission_classes=[permissions.AllowAny])
    def visitor_messages(self, request):
        visitor_id = request.query_params.get('visitor_id')
        if not visitor_id:
            return Response({'error': 'visitor_id parameter is required'}, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            conversations = Conversation.objects.filter(visitor_id=visitor_id).order_by('started_at')
            
            if not conversations.exists():
                return Response({
                    'visitor_id': visitor_id,
                    'conversations': [],
                    'total_conversations': 0,
                    'total_messages': 0
                })
            
            conversation_data = []
            total_messages = 0
            
            for conversation in conversations:
                messages = Message.objects.filter(conversation_id=conversation).order_by('sent_at')
                messages_data = MessageSerializer(messages, many=True).data
                total_messages += messages.count()
                
                conversation_info = {
                    'conversation_id': conversation.id,
                    'chatbot_name': conversation.chatbot_id.name if conversation.chatbot_id else None,
                    'started_at': conversation.started_at,
                    'status': conversation.status,
                    'last_activity_at': conversation.last_activity_at,
                    'messages': messages_data
                }
                conversation_data.append(conversation_info)
            
            return Response({
                'visitor_id': visitor_id,
                'conversations': conversation_data,
                'total_conversations': conversations.count(),
                'total_messages': total_messages
            })
            
        except Exception as e:
            return Response({
                'error': f'An error occurred while fetching visitor messages: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def _update_conversation_statuses(self, conversations):
        from ..utils import detect_conversation_status

        for conversation in conversations:
            messages = Message.objects.filter(conversation_id=conversation).order_by('sent_at')
            message_contents = [msg.content for msg in messages]
            detected_status = detect_conversation_status(message_contents)
            if conversation.status != detected_status:
                conversation.status = detected_status
                conversation.save(update_fields=["status"]) 