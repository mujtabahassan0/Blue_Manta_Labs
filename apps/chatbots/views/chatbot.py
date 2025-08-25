from rest_framework import viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated

from django.conf import settings
from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone

from apps.accounts.permissions import IsOrganizationAuthenticated, IsPlatformAdmin, IsOrganizationOrPlatformAdmin
from apps.accounts.models.admin_models import PlatformAdmins
from apps.accounts.models.organization_models import Organization
from apps.accounts.utils import get_organization_from_request
from apps.Leads.models import Lead
from apps.integrations.models.integration import Integration
from apps.integrations.models.choices import Provider_Choices

from ..models.appointment import Appointment
from ..models.chatbot import Chatbot
from ..models.conversation import Conversation, Conversation_Status_Choices
from ..models.datasource import DataSource
from ..models.message import Message, Sender_Choices
from ..models.visitor import Visitor
from ..serializers.chatbot import (
    ChatbotCreateSerializer,
    ChatbotSerializer,
    ChatbotUpdateSerializer,
    ChatRequestSerializer,
)
from ..serializers.conversation import ConversationSerializer
from ..serializers.datasource import DataSourceCreateSerializer, DataSourceSerializer
from ..serializers.message import MessageSerializer
from ..utils import document_processor
from .mixins import EnhancedChatMixin

import openai
import os
import json
import logging
import re
import uuid
import requests
from dateutil import parser as date_parser
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


class ChatbotViewSet(EnhancedChatMixin, viewsets.ModelViewSet):
    queryset = Chatbot.objects.all()
    serializer_class = ChatbotSerializer
    permission_classes = [IsOrganizationAuthenticated]

    def get_queryset(self):
        if hasattr(self, "action") and self.action in ["chat", "appearance"]:
            return self.queryset
        if (
            hasattr(self.request, "user")
            and hasattr(self.request.user, "id")
            and not self.request.user.is_anonymous
        ):
            return self.queryset.filter(organization=self.request.user)
        return self.queryset.none()

    def get_serializer_class(self):
        if self.action == "create":
            return ChatbotCreateSerializer
        elif self.action in ["update", "partial_update"]:
            return ChatbotUpdateSerializer
        return ChatbotSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        chatbot = serializer.save()

        text_prompt_processing_result = None
        text_prompt = serializer.validated_data.get('text_prompt')
        
        has_valid_text_prompt = False
        if isinstance(text_prompt, dict):
            has_valid_text_prompt = any(
                text and str(text).strip() 
                for text in text_prompt.values()
            )
        elif isinstance(text_prompt, str) and text_prompt.strip():
            has_valid_text_prompt = True
            
        if has_valid_text_prompt:
            try:
                text_prompt_processing_result = document_processor.process_text_prompt(
                    text_prompt=text_prompt, chatbot_id=chatbot.id
                )
                logger.info(
                    f"Text prompt processing result for chatbot {chatbot.id}: {text_prompt_processing_result}"
                )
            except Exception as e:
                logger.error(
                    f"Error processing text_prompt for chatbot {chatbot.id}: {str(e)}"
                )
                text_prompt_processing_result = {
                    "success": False,
                    "message": f"Error processing text_prompt: {str(e)}",
                }

        response_serializer = ChatbotSerializer(chatbot)
        response_data = response_serializer.data

        if text_prompt_processing_result:
            if text_prompt_processing_result.get('success'):
                response_data['text_prompt_processing'] = {
                    'success': True,
                    'message': text_prompt_processing_result.get('message'),
                    'chunks_count': text_prompt_processing_result.get('chunks_count'),
                    'embeddings_count': text_prompt_processing_result.get('embeddings_count'),
                    'processed_languages': text_prompt_processing_result.get('processed_languages', [])
                }
            else:
                response_data["text_prompt_processing"] = {
                    "success": False,
                    "message": text_prompt_processing_result.get("message"),
                }

        headers = self.get_success_headers(response_data)
        return Response(response_data, status=status.HTTP_201_CREATED, headers=headers)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)

        text_prompt_processing_result = None
        new_text_prompt = serializer.validated_data.get("text_prompt")
        old_text_prompt = instance.text_prompt

        if new_text_prompt != old_text_prompt:
            try:
                collection_name = document_processor.create_collection_name(instance.id)
                
                deletion_result = document_processor.delete_text_prompt_embeddings(collection_name, instance.id)
                logger.info(f"Deleted text_prompt embeddings for chatbot {instance.id}: {deletion_result}")
                
                has_valid_text_prompt = False
                if isinstance(new_text_prompt, dict):
                    has_valid_text_prompt = any(
                        text and str(text).strip() 
                        for text in new_text_prompt.values()
                    )
                elif isinstance(new_text_prompt, str) and new_text_prompt.strip():
                    has_valid_text_prompt = True
                
                if has_valid_text_prompt:
                    text_prompt_processing_result = document_processor.process_text_prompt(
                        text_prompt=new_text_prompt,
                        chatbot_id=instance.id
                    )

            except Exception as e:
                logger.error(
                    f"Error updating text_prompt embeddings for chatbot {instance.id}: {str(e)}"
                )
                text_prompt_processing_result = {
                    "success": False,
                    "message": f"Error updating text_prompt embeddings: {str(e)}",
                }

        self.perform_update(serializer)

        response_data = {
            "message": "Chatbot updated successfully",
            "data": serializer.data,
        }

        if text_prompt_processing_result:
            if text_prompt_processing_result.get('success'):
                response_data['text_prompt_processing'] = {
                    'success': True,
                    'message': text_prompt_processing_result.get('message'),
                    'chunks_count': text_prompt_processing_result.get('chunks_count'),
                    'embeddings_count': text_prompt_processing_result.get('embeddings_count'),
                    'processed_languages': text_prompt_processing_result.get('processed_languages', [])
                }
            else:
                response_data["text_prompt_processing"] = {
                    "success": False,
                    "message": text_prompt_processing_result.get("message"),
                }
        
        headers = self.get_success_headers(response_data)
        return Response(response_data, status=status.HTTP_200_OK, headers=headers)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()

        cleanup_info = {
            "data_sources_deleted": 0,
            "files_deleted": 0,
            "embeddings_deleted": 0,
            "text_prompt_embeddings_deleted": 0,
            "logo_deleted": False,
            "image_deleted": False,
        }

        try:
            try:
                collection_name = document_processor.create_collection_name(instance.id)
                text_prompt_deletion_result = (
                    document_processor.delete_text_prompt_embeddings(
                        collection_name, instance.id
                    )
                )
                if text_prompt_deletion_result.get("success", False):
                    cleanup_info[
                        "text_prompt_embeddings_deleted"
                    ] = text_prompt_deletion_result.get("deleted_count", 0)
                logger.info(
                    f"Text prompt embeddings deletion result for chatbot {instance.id}: {text_prompt_deletion_result}"
                )
            except Exception as e:
                logger.error(
                    f"Error deleting text_prompt embeddings for chatbot {instance.id}: {str(e)}"
                )

            data_sources = DataSource.objects.filter(chatbot_id=instance)

            for data_source in data_sources:
                try:
                    if data_source.file:
                        try:
                            data_source.file.delete(save=False)
                            cleanup_info["files_deleted"] += 1
                            logger.info(
                                f"Deleted S3 file for datasource {data_source.id}: {data_source.file.name}"
                            )
                        except Exception as e:
                            logger.error(
                                f"Error deleting S3 file for datasource {data_source.id}: {str(e)}"
                            )

                    if data_source.source_type in [
                        "pdf",
                        "docx",
                        "txt",
                        "csv",
                        "xlsx",
                        "xls",
                    ]:
                        try:
                            collection_name = document_processor.create_collection_name(
                                instance.id
                            )
                            deletion_result = (
                                document_processor.delete_datasource_embeddings(
                                    collection_name, data_source.id
                                )
                            )
                            if deletion_result.get("success", False):
                                cleanup_info[
                                    "embeddings_deleted"
                                ] += deletion_result.get("deleted_count", 0)
                            logger.info(
                                f"Embeddings deletion result for datasource {data_source.id}: {deletion_result}"
                            )
                        except Exception as e:
                            logger.error(
                                f"Error deleting embeddings for datasource {data_source.id}: {str(e)}"
                            )

                    data_source.delete()
                    cleanup_info["data_sources_deleted"] += 1
                    logger.info(
                        f"Deleted datasource {data_source.id} for chatbot {instance.id}"
                    )

                except Exception as e:
                    logger.error(
                        f"Error deleting datasource {data_source.id}: {str(e)}"
                    )

            if hasattr(instance, "logo") and instance.logo:
                try:
                    instance.logo.delete(save=False)
                    cleanup_info["logo_deleted"] = True
                    logger.info(
                        f"Deleted logo for chatbot {instance.id}: {instance.logo.name}"
                    )
                except Exception as e:
                    logger.error(
                        f"Error deleting logo for chatbot {instance.id}: {str(e)}"
                    )

            if hasattr(instance, "image") and instance.image:
                try:
                    instance.image.delete(save=False)
                    cleanup_info["image_deleted"] = True
                    logger.info(
                        f"Deleted image for chatbot {instance.id}: {instance.image.name}"
                    )
                except Exception as e:
                    logger.error(
                        f"Error deleting image for chatbot {instance.id}: {str(e)}"
                    )

        except Exception as e:
            logger.error(f"Error during chatbot cleanup for {instance.id}: {str(e)}")

        self.perform_destroy(instance)

        return Response(
            {"message": "Chatbot deleted successfully", "cleanup_info": cleanup_info},
            status=status.HTTP_200_OK,
        )

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(detail=True, methods=["get"], permission_classes=[permissions.AllowAny])
    def appearance(self, request, pk=None):
        try:
            chatbot = self.get_object()
        except Chatbot.DoesNotExist:
            return Response(
                {"error": "Chatbot not found"}, status=status.HTTP_404_NOT_FOUND
            )

        appearance_data = {
            "header_color": chatbot.header_color,
            "user_message_bubble_color": chatbot.user_message_bubble_color,
            "bot_message_bubble_color": chatbot.bot_message_bubble_color,
            "user_text_color": chatbot.user_text_color,
            "bot_text_color": chatbot.bot_text_color,
            "send_button_color": chatbot.send_button_color,
            "image": None,
            "logo": None,
        }

        if chatbot.image:
            appearance_data["image"] = request.build_absolute_uri(chatbot.image.url)

        if chatbot.logo:
            appearance_data["logo"] = request.build_absolute_uri(chatbot.logo.url)

        return Response(
            {"success": True, "data": appearance_data}, status=status.HTTP_200_OK
        )

    @action(detail=False, methods=["get"], permission_classes=[IsPlatformAdmin])
    def organization_chatbots(self, request):
        if not isinstance(request.user, PlatformAdmins):
            return Response(
                {"error": "This endpoint is only accessible by Platform Admins"},
                status=status.HTTP_403_FORBIDDEN,
            )
        org_id = request.query_params.get("organization_id")
        if not org_id:
            return Response({"error": "organization_id is required"}, status=400)
        try:
            organization = Organization.objects.get(id=org_id)
        except Organization.DoesNotExist:
            return Response({"error": "Organization not found"}, status=404)
        try:
            chatbots = Chatbot.objects.filter(organization=organization)
            serializer = self.get_serializer(chatbots, many=True)
            return Response(
                {
                    "organization": {
                        "id": organization.id,
                        "name": f"{organization.first_name} {organization.last_name}",
                        "contact_email": organization.contact_email,
                    },
                    "chatbots": serializer.data,
                    "total_count": chatbots.count(),
                }
            )
        except Exception as e:
            return Response(
                {"error": f"Failed to fetch chatbots: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=True, methods=["post"], permission_classes=[permissions.AllowAny])
    def chat(self, request, pk=None):
        try:
            logger.info(f"📥 CHAT REQUEST RECEIVED:")
            logger.info(f"   ✅ Method: {request.method}")
            logger.info(f"   ✅ Content-Type: {request.content_type}")
            logger.info(f"   ✅ Request Data: {request.data}")
            logger.info(f"   ✅ Chatbot PK: {pk}")
            
            serializer = ChatRequestSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            
            logger.info(f"   ✅ Request validation passed")
            logger.info(f"   ✅ Validated data: {serializer.validated_data}")
            chatbot = self.get_object()
            organization = chatbot.organization
            openai_api_key = os.getenv('OPENAI_API_KEY')
            if not openai_api_key:
                visitor_id = serializer.validated_data.get('visitor_id')
                if not visitor_id:
                    visitor_id = str(uuid.uuid4())
                
                try:
                    conversation = Conversation.objects.get(chatbot_id=chatbot, visitor_id=visitor_id, ended_at__isnull=True)
                    created = False
                except Conversation.DoesNotExist:
                    had_previous_conversation = Conversation.objects.filter(
                        chatbot_id=chatbot, 
                        visitor_id=visitor_id, 
                        ended_at__isnull=False
                    ).exists()
                    
                    conversation = Conversation.objects.create(
                        chatbot_id=chatbot,
                        visitor_id=visitor_id,
                        started_at=timezone.now()
                    )
                    created = True
                    
                    if had_previous_conversation:
                        logger.info(f"[CONVERSATION] Visitor {visitor_id} returned after conversation timeout - starting new conversation {conversation.id}")
                
                error_message = "Please provide your OpenAI API key to use this chatbot. Contact your administrator to set up the API key for your organization."
                Message.objects.create(conversation_id=conversation, sender=Sender_Choices.BOT, content=error_message)
                return Response({
                    'visitor_id': visitor_id,
                    'message': error_message,
                    'requires_info': False,
                    'conversation_id': conversation.id,
                    'error': 'OpenAI API key not configured for this organization'
                })

            visitor_id = serializer.validated_data.get('visitor_id')
            if not visitor_id:
                visitor_id = str(uuid.uuid4())
                
            try:
                conversation = Conversation.objects.get(chatbot_id=chatbot, visitor_id=visitor_id, ended_at__isnull=True)
                created = False
            except Conversation.DoesNotExist:
                had_previous_conversation = Conversation.objects.filter(
                    chatbot_id=chatbot, 
                    visitor_id=visitor_id, 
                    ended_at__isnull=False
                ).exists()
                
                conversation = Conversation.objects.create(
                    chatbot_id=chatbot,
                    visitor_id=visitor_id,
                    started_at=timezone.now()
                )
                created = True
                
                if had_previous_conversation:
                    logger.info(f"[CONVERSATION] Visitor {visitor_id} returned after conversation timeout - starting new conversation {conversation.id}")
            
            visitor = Visitor.objects.filter(anon_id=visitor_id).first()
            user_message = serializer.validated_data.get('message', '').strip()
            
            Message.objects.create(
                conversation_id=conversation,
                sender=Sender_Choices.VISITOR,
                content=user_message
            )
            
            if not (visitor and visitor.name and visitor.email):
                name, email = self._extract_user_info(user_message, openai_api_key)
                if name and email:
                    if visitor:
                        visitor.name = name
                        visitor.email = email
                        visitor.save(update_fields=['name', 'email'])
                    else:
                        visitor = Visitor.objects.create(
                            organization_id=chatbot.organization,
                            anon_id=visitor_id,
                            ip_address=request.META.get('REMOTE_ADDR', ''),
                            name=name,
                            email=email
                        )
                    self._create_lead_async(visitor, chatbot, name, email)
                    
                    info_response = f"Thank you {name}! I have your information."
                    Message.objects.create(
                        conversation_id=conversation,
                        sender=Sender_Choices.BOT,
                        content=info_response
                    )
                    
                    if len(user_message.strip()) > len(f"{name} {email}") + 10:
                        document_processor.store_user_message_if_new(visitor_id, user_message)
                        return self._process_with_intelligent_rag(user_message, chatbot, conversation, visitor_id, openai_api_key)
                    else:
                        help_response = "How can I help you today?"
                        Message.objects.create(
                            conversation_id=conversation,
                            sender=Sender_Choices.BOT,
                            content=help_response
                        )
                        return Response({
                            'visitor_id': visitor_id,
                            'message': f"{info_response} {help_response}",
                            'requires_info': False,
                            'conversation_id': conversation.id
                        })
                else:
                    bot_response = "Please provide your name and email address to continue."
                    Message.objects.create(
                        conversation_id=conversation,
                        sender=Sender_Choices.BOT,
                        content=bot_response
                    )
                    return Response({
                        'visitor_id': visitor_id,
                        'message': bot_response,
                        'requires_info': True,
                        'conversation_id': conversation.id
                    })
            
            scheduling_keywords = [
                'schedule a call', 'schedule call', 'book a call', 'book call', 
                'schedule meeting', 'book meeting', 'schedule appointment', 
                'book appointment', 'set up call', 'arrange call', 'schedule time',
                'book time', 'meeting', 'appointment', 'call'
            ]
            
            is_scheduling_request = any(keyword in user_message.lower() for keyword in scheduling_keywords)
            
            if is_scheduling_request:
                try:
                    calendly_integration = Integration.objects.get(
                        organization=organization,
                        provider=Provider_Choices.CALENDLY,
                        is_active=True
                    )
                    
                    scheduling_url = calendly_integration.config_blob.get('scheduling_url')
                    
                    if scheduling_url:
                        bot_response = f"I'd be happy to help you schedule a call! You can book a time that works for you using this link: {scheduling_url}"
                        Message.objects.create(conversation_id=conversation, sender=Sender_Choices.BOT, content=bot_response)
                        return Response({
                            'visitor_id': visitor_id,
                            'message': bot_response,
                            'requires_info': False,
                            'conversation_id': conversation.id,
                            'calendly_url': scheduling_url
                        })
                    else:
                        bot_response = "I'd like to help you schedule a call, but our booking system is currently unavailable. Please contact us directly or try again later."
                        Message.objects.create(conversation_id=conversation, sender=Sender_Choices.BOT, content=bot_response)
                        return Response({
                            'visitor_id': visitor_id,
                            'message': bot_response,
                            'requires_info': False,
                            'conversation_id': conversation.id
                        })
                        
                except Integration.DoesNotExist:
                    bot_response = "I'd like to help you schedule a call, but our booking system is currently unavailable. Please contact us directly or try again later."
                    Message.objects.create(conversation_id=conversation, sender=Sender_Choices.BOT, content=bot_response)
                    return Response({
                        'visitor_id': visitor_id,
                        'message': bot_response,
                        'requires_info': False,
                        'conversation_id': conversation.id
                    })

            document_processor.store_user_message_if_new(visitor_id, user_message)
            
            return self._process_with_intelligent_rag(user_message, chatbot, conversation, visitor_id, openai_api_key)
            
        except Chatbot.DoesNotExist:
            return Response({'error': 'Chatbot not found'}, status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({'error': f'An error occurred: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['get'], permission_classes=[IsOrganizationOrPlatformAdmin])
    def stats(self, request):
        from ..models.chatbot import Chatbot
        from ..models.conversation import Conversation
        from ..models.message import Message
        user = request.user
        if isinstance(user, PlatformAdmins):
            org_id = request.query_params.get('organization_id')
            if not org_id:
                return Response({'error': 'organization_id is required for platform admin'}, status=400)
            try:
                organization = Organization.objects.get(id=org_id)
            except Organization.DoesNotExist:
                return Response({'error': 'Organization not found'}, status=404)
        elif isinstance(user, Organization):
            if request.query_params.get('organization_id'):
                return Response({'error': 'Organization users cannot specify organization_id'}, status=403)
            organization = user
        else:
            return Response({'error': 'Invalid user type'}, status=403)

        chatbots = Chatbot.objects.filter(organization=organization)
        chatbot_ids = chatbots.values_list('id', flat=True)
        total_chatbots = chatbots.count()
        total_conversations = Conversation.objects.filter(chatbot_id__in=chatbot_ids).count()
        total_messages = Message.objects.filter(conversation_id__chatbot_id__in=chatbot_ids).count()

        from django.db.models import Count
        most_interacted = (
            Chatbot.objects.filter(organization=organization)
            .annotate(message_count=Count('conversation__message'))
            .order_by('-message_count')[:3]
        )
        most_interacted_chatbots = [
            {
                'id': bot.id,
                'name': bot.name,
                'message_count': bot.message_count
            }
            for bot in most_interacted
        ]

        return Response({
            'total_chatbots': total_chatbots,
            'total_conversations': total_conversations,
            'total_messages': total_messages,
            'most_interacted_chatbots': most_interacted_chatbots
        })
