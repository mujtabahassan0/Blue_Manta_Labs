from rest_framework.response import Response
from django.core.cache import cache
from django.utils import timezone

from apps.accounts.models.admin_models import PlatformAdmins
from apps.accounts.models.organization_models import Organization
from apps.Leads.models import Lead

from ..models.datasource import DataSource
from ..models.message import Message, Sender_Choices
from ..models.visitor import Visitor
from ..models.conversation import Conversation

from ..utils import document_processor

from ..RAG.intelligent_rag import (
    IntelligentRAGProcessor, 
    RAGContext, 
    PreprocessingResult,
    create_intelligent_rag_processor,
    LanguageCode,
    ResponseIntent
)

import openai
import os
import json
import logging
import re
import uuid
from typing import Dict, List, Any, Optional, Tuple

logger = logging.getLogger(__name__)


class EnhancedChatMixin:
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._intelligent_rag_processor = None
    
    def _get_intelligent_rag_processor(self, openai_api_key: str) -> IntelligentRAGProcessor:
        if self._intelligent_rag_processor is None:
            self._intelligent_rag_processor = create_intelligent_rag_processor(openai_api_key)
        return self._intelligent_rag_processor
    
    def _process_with_intelligent_rag(self, user_message: str, chatbot, conversation, 
                                    visitor_id: str, openai_api_key: str) -> Response:
        try:
            rag_processor = self._get_intelligent_rag_processor(openai_api_key)
            collection_name = document_processor.create_collection_name(chatbot.id)
            
            relevant_chunks = []
            try:
                relevant_chunks = document_processor.search_similar_chunks(
                    collection_name=collection_name,
                    query_text=user_message,
                    limit=10,
                    chatbot_id=chatbot.id
                )
                logger.info(f"Retrieved {len(relevant_chunks)} chunks for query: '{user_message[:50]}...'")
                for i, chunk in enumerate(relevant_chunks[:5]):
                    logger.info(f"Chunk {i+1}: {chunk.get('text', '')[:100]}... | source_type: {chunk.get('source_type')} | datasource_id: {chunk.get('datasource_id')} | score: {chunk.get('score', 0):.3f}")
                
                if relevant_chunks:
                    logger.info(f"DEBUG: Found {len(relevant_chunks)} chunks total:")
                    for i, chunk in enumerate(relevant_chunks):
                        logger.info(f"  Chunk {i+1}: '{chunk.get('text', '')[:50]}...' | type: {chunk.get('source_type')} | score: {chunk.get('score', 0):.3f}")
                else:
                    logger.warning("DEBUG: No chunks found in search results")
                    
            except Exception as e:
                logger.error(f"Error searching for chunks: {str(e)}")
                relevant_chunks = []
            
            user_memory = []
            try:
                user_memory = document_processor.search_similar_user_messages(
                    visitor_id, user_message, limit=10, threshold=0.2
                )
                logger.info(f"Retrieved {len(user_memory)} user memory items")
            except Exception as e:
                logger.warning(f"User memory retrieval failed (likely new user): {str(e)}")
            
            recent_messages = Message.objects.filter(
                conversation_id=conversation
            ).order_by('-sent_at').values('sender', 'content')[:10]
            conversation_history = []
            for msg in reversed(list(recent_messages)):
                role = "user" if msg['sender'] == Sender_Choices.VISITOR else "assistant"
                conversation_history.append({"role": role, "content": msg['content']})
            
            preprocessing = rag_processor.preprocess_query(
                user_message=user_message,
                context_available=len(relevant_chunks) > 0
            )
            logger.info(f"Intelligent RAG Analysis - Language: {preprocessing.detected_language.value}, "
                       f"Intent: {preprocessing.intent.value}, Relevance: {preprocessing.relevance_score:.2f}, "
                       f"Should Respond: {preprocessing.should_respond}")
            
            has_context = len(relevant_chunks) > 0 or len(user_memory) > 0 or len(conversation_history) > 0
            
            if not has_context:
                logger.warning("No context available (no chunks, no user memory, no conversation history)")
                return self._generate_fallback_response(user_message, chatbot, conversation, visitor_id, openai_api_key)
            
            if relevant_chunks:
                document_chunks = [c for c in relevant_chunks if c.get('source_type') in ['document', 'text_prompt'] or c.get('datasource_id') not in (None, '', 0)]
                conversation_only_chunks = [c for c in relevant_chunks if c.get('source_type') == 'conversation']
                
                logger.info(f"Chunk analysis: {len(document_chunks)} document/text_prompt chunks, {len(conversation_only_chunks)} conversation chunks")
                
                if not document_chunks and conversation_only_chunks:
                    logger.warning("Only conversation chunks found (questions without answers), using fallback response")
                    return self._generate_fallback_response(user_message, chatbot, conversation, visitor_id, openai_api_key)
            
            if not relevant_chunks and preprocessing.relevance_score < 0.5:
                logger.warning("No document chunks found and low relevance score, triggering fallback.")
                return self._generate_fallback_response(user_message, chatbot, conversation, visitor_id, openai_api_key)
            
            if relevant_chunks and preprocessing.should_respond and preprocessing.relevance_score < 0.8:
                try:
                    context_relevance = rag_processor.calculate_context_relevance(user_message, relevant_chunks)
                    logger.info(f"Enhanced context relevance score: {context_relevance:.2f}")
                    if context_relevance < 0.4:
                        logger.warning(f"Enhanced relevance check failed: {context_relevance:.2f} < 0.4, using fallback")
                        preprocessing.should_respond = False
                        preprocessing.relevance_score = context_relevance
                    elif context_relevance > preprocessing.relevance_score:
                        preprocessing.relevance_score = context_relevance
                        logger.info(f"Enhanced relevance improved score to {context_relevance:.2f}")
                except Exception as e:
                    logger.error(f"Enhanced relevance calculation failed: {str(e)}")
                    logger.info("Continuing with initial preprocessing results due to enhanced check failure")
            
            rag_context = RAGContext(
                relevant_chunks=relevant_chunks,
                user_memory=user_memory,
                conversation_history=conversation_history,
                metadata={
                    "chatbot_id": chatbot.id,
                    "visitor_id": visitor_id,
                    "timestamp": timezone.now().isoformat()
                }
            )
            
            bot_response = rag_processor.generate_intelligent_response(
                user_message=user_message,
                preprocessing=preprocessing,
                rag_context=rag_context,
                chatbot_personality=chatbot.system_prompt
            )
            
            self._store_conversation_embedding_intelligent(user_message, chatbot, visitor_id, preprocessing)
            Message.objects.create(
                conversation_id=conversation,
                sender=Sender_Choices.BOT,
                content=bot_response
            )
            
            response_data = {
                'visitor_id': visitor_id,
                'message': bot_response,
                'requires_info': False,
                'conversation_id': conversation.id,
                'used_intelligent_rag': True,
                'detected_language': preprocessing.detected_language.value,
                'detected_intent': preprocessing.intent.value,
                'relevance_score': preprocessing.relevance_score,
                'confidence': preprocessing.confidence,
                'context_chunks_used': len(relevant_chunks)
            }
            
            logger.info(f"🚀 INTELLIGENT RAG RESPONSE READY:")
            logger.info(f"   ✅ Response Generated: {bot_response[:100]}...")
            logger.info(f"   ✅ Message Length: {len(bot_response)} characters")
            logger.info(f"   ✅ Visitor ID: {visitor_id}")
            logger.info(f"   ✅ Conversation ID: {conversation.id}")
            logger.info(f"   ✅ Response Data Keys: {list(response_data.keys())}")
            logger.info(f"   ✅ Returning Response to Frontend")
            
            return Response(response_data)
        except Exception as e:
            logger.error(f"Intelligent RAG processing failed: {str(e)}")
            import traceback
            logger.error(f"Full traceback: {traceback.format_exc()}")
            return self._fallback_to_existing_rag(user_message, chatbot, conversation, visitor_id, openai_api_key)
    
    def _store_conversation_embedding_intelligent(self, user_message: str, chatbot, visitor_id: str, 
                                                preprocessing: PreprocessingResult):
        try:
            collection_name = document_processor.create_collection_name(chatbot.id)
            user_embedding = document_processor.generate_embeddings([user_message])
            
            detected_language = "spanish" if preprocessing.detected_language == LanguageCode.SPANISH else "english"
            
            metadata = {
                "datasource_id": None,
                "chatbot_id": chatbot.id,
                "source_type": "conversation",
                "language": detected_language,
                "intent": preprocessing.intent.value,
                "created_at": timezone.now().isoformat(),
                "visitor_id": visitor_id
            }
            
            document_processor.store_embeddings(
                collection_name=collection_name,
                chunks=[user_message],
                embeddings=user_embedding,
                metadata=metadata
            )
            
            logger.info(f"Stored intelligent conversation embedding - Language: {detected_language}, Intent: {preprocessing.intent.value}")
            
        except Exception as e:
            logger.error(f"Error storing intelligent conversation embedding: {str(e)}")
    
    def _fallback_to_existing_rag(self, user_message: str, chatbot, conversation, visitor_id: str, openai_api_key: str) -> Response:
        logger.info("Falling back to existing RAG system")
        
        try:
            return self._generate_ai_response_existing(chatbot, conversation, user_message, visitor_id, openai_api_key)
        except Exception as e:
            logger.error(f"Fallback RAG also failed: {str(e)}")
            error_response = "I'm having technical difficulties. Please try again."
            Message.objects.create(
                conversation_id=conversation,
                sender=Sender_Choices.BOT,
                content=error_response
            )
            return Response({
                'visitor_id': visitor_id,
                'message': error_response,
                'requires_info': False,
                'conversation_id': conversation.id,
                'error': 'Both intelligent and fallback RAG failed'
            })
    
    def _generate_ai_response_existing(self, chatbot, conversation, user_message, visitor_id, openai_api_key):
        response_text = "I'm processing your request using the fallback system."
        
        Message.objects.create(
            conversation_id=conversation,
            sender=Sender_Choices.BOT,
            content=response_text
        )
        
        return Response({
            'visitor_id': visitor_id,
            'message': response_text,
            'requires_info': False,
            'conversation_id': conversation.id,
            'used_fallback': True
        })
    
    def _get_or_create_conversation(self, chatbot, visitor_id: str) -> Tuple[Any, bool, Dict[str, Any]]:
        try:
            conversation = Conversation.objects.select_related('chatbot_id').get(
                chatbot_id=chatbot, 
                visitor_id=visitor_id, 
                ended_at__isnull=True
            )
            return conversation, False, {}
            
        except Conversation.DoesNotExist:
            had_previous = Conversation.objects.filter(
                chatbot_id=chatbot, 
                visitor_id=visitor_id, 
                ended_at__isnull=False
            ).exists()
            
            conversation = Conversation.objects.create(
                chatbot_id=chatbot,
                visitor_id=visitor_id,
                started_at=timezone.now()
            )
            
            if had_previous:
                logger.info(f"[CONVERSATION] Visitor {visitor_id} returned after conversation timeout - starting new conversation {conversation.id}")
            
            return conversation, True, {}
    
    def _detect_language(self, text: str) -> str:
        cache_key = f"lang_detect_{hash(text)}"
        cached_result = cache.get(cache_key)
        if cached_result:
            return cached_result
        
        spanish_indicators = [
            'hola', 'gracias', 'por favor', 'buenas', 'días', 'noches', 
            'cómo', 'está', 'bien', 'sí', 'no', 'dónde', 'cuándo',
            'qué', 'quién', 'ayuda', 'necesito'
        ]
        
        text_lower = text.lower()
        spanish_count = sum(1 for word in spanish_indicators if word in text_lower)
        
        language = 'spanish' if spanish_count >= 2 else 'english'
        
        cache.set(cache_key, language, 3600)
        return language
    
    def _extract_user_info(self, message: str, openai_api_key: str) -> Tuple[str, str]:
        try:
            extract_prompt = f"""You are an expert at extracting names and email addresses from user messages. Extract the person's name and email from the message below.

IMPORTANT: Look for ANY format - names and emails can be provided in many ways:
- "John and john@gmail.com"
- "My name is Sarah, email: sarah@company.com"
- "I'm Mike, contact me at mike.jones@outlook.com"
- "ali and ali@gmail.com"
- "Tom Smith tom.smith@domain.com"
- "Name: Jessica Email: jess@test.com"

Extract what you find and return ONLY a JSON object:

{{"name": "extracted_name", "email": "extracted_email"}}

If you can't find a name, use empty string: {{"name": "", "email": "found_email"}}
If you can't find an email, use empty string: {{"name": "found_name", "email": ""}}
If you find nothing, return: {{"name": "", "email": ""}}

User message: "{message}"

JSON response:"""
            
            openai.api_key = openai_api_key
            response = openai.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": extract_prompt}],
                max_tokens=100,
                temperature=0,
            )
            
            content = response.choices[0].message.content.strip()
            
            json_match = re.search(r'\{.*?\}', content, re.DOTALL)
            if json_match:
                content = json_match.group()
            else:
                logger.warning(f"No JSON found in OpenAI response: {content}")
                return '', ''
            
            try:
                extracted = json.loads(content)
                name = extracted.get('name', '').strip()
                email = extracted.get('email', '').strip()
                
                if email and '@' not in email:
                    email = ''
                if name and (len(name) < 1 or len(name) > 100):
                    name = ''
                
                logger.info(f"Extracted info - Name: '{name}', Email: '{email}' from message: '{message}'")
                return name, email
                
            except json.JSONDecodeError as e:
                logger.warning(f"JSON decode error: {e}, content: {content}")
                return '', ''
                
        except Exception as e:
            logger.error(f"User info extraction failed: {str(e)}")
            return '', ''
    
    def _handle_visitor_info_collection(self, visitor, visitor_id: str, user_message: str, 
                                      conversation, chatbot, request, openai_api_key: str) -> Optional[Response]:
        if not (visitor and visitor.name and visitor.email):
            if not user_message or user_message.lower() in ["hi", "hello", "hey"]:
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
                
                bot_response = f"Thank you {name}! I have your information. Now, how can I help you today?"
                Message.objects.create(
                    conversation_id=conversation,
                    sender=Sender_Choices.BOT,
                    content=bot_response
                )
                return Response({
                    'visitor_id': visitor_id,
                    'message': bot_response,
                    'requires_info': False,
                    'conversation_id': conversation.id
                })
            else:
                bot_response = "I need both your name and email address to continue. Please provide them in your message."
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
        
        return None
    
    def _create_lead_async(self, visitor, chatbot, name: str, email: str):
        try:
            lead, created = Lead.objects.get_or_create(
                visitor=visitor,
                chatbot=chatbot,
                defaults={
                    'organization': chatbot.organization,
                    'name': name,
                    'email': email,
                    'status': 'new'
                }
            )

            from apps.integrations.emitters import emit_lead_created

            emit_lead_created(lead, chatbot, chatbot.organization)

        except Exception as e:
            logger.error(f"Lead creation failed: {str(e)}")
    
    def _handle_scheduling_request(self, user_message: str, organization, conversation, visitor_id: str) -> Optional[Response]:
        from apps.integrations.models.integration import Integration
        from apps.integrations.models.choices import Provider_Choices
        
        scheduling_keywords = [
            'schedule a call', 'schedule call', 'book a call', 'book call', 
            'schedule meeting', 'book meeting', 'schedule appointment', 
            'book appointment', 'set up call', 'arrange call', 'schedule time',
            'book time', 'meeting', 'appointment', 'call'
        ]
        
        if not any(keyword in user_message.lower() for keyword in scheduling_keywords):
            return None
        
        cache_key = f"calendly_integration_{organization.id}"
        scheduling_url = cache.get(cache_key)
        
        if scheduling_url is None:
            try:
                calendly_integration = Integration.objects.get(
                    organization=organization,
                    provider=Provider_Choices.CALENDLY,
                    is_active=True
                )
                scheduling_url = calendly_integration.config_blob.get('scheduling_url', '')
                cache.set(cache_key, scheduling_url, 3600)
            except Integration.DoesNotExist:
                scheduling_url = ''
                cache.set(cache_key, '', 3600)
        
        if scheduling_url:
            bot_response = f"I'd be happy to help you schedule a call! You can book a time that works for you using this link: {scheduling_url}"
            Message.objects.create(
                conversation_id=conversation,
                sender=Sender_Choices.BOT,
                content=bot_response
            )
            return Response({
                'visitor_id': visitor_id,
                'message': bot_response,
                'requires_info': False,
                'conversation_id': conversation.id,
                'calendly_url': scheduling_url
            })
        else:
            bot_response = "I'd like to help you schedule a call, but our booking system is currently unavailable. Please contact us directly or try again later."
            Message.objects.create(
                conversation_id=conversation,
                sender=Sender_Choices.BOT,
                content=bot_response
            )
            return Response({
                'visitor_id': visitor_id,
                'message': bot_response,
                'requires_info': False,
                'conversation_id': conversation.id
            })
    
    def _get_rag_context(self, chatbot, user_message: str, visitor_id: str, conversation) -> Tuple[str, List[Dict], bool]:
        try:
            collection_name = document_processor.create_collection_name(chatbot.id)
            
            relevant_chunks = document_processor.search_similar_chunks(
                collection_name=collection_name,
                query_text=user_message,
                limit=5,
                chatbot_id=chatbot.id
            )
            
            logger.info(f"Found {len(relevant_chunks)} relevant chunks for query: '{user_message[:50]}...'")
            
            if not relevant_chunks:
                conversation_chunks = document_processor.search_conversation_chunks(
                    collection_name, user_message, limit=3
                )
                relevant_chunks.extend(conversation_chunks)
                logger.info(f"Found {len(conversation_chunks)} conversation chunks")
            
            messages = Message.objects.filter(
                conversation_id=conversation
            ).order_by('sent_at').values('sender', 'content')
            
            conversation_history = []
            for msg in messages:
                role = "User" if msg['sender'] == Sender_Choices.VISITOR else "Assistant"
                conversation_history.append(f"{role}: {msg['content']}")
            
            conversation_context = "\n".join(conversation_history) if conversation_history else ""
            
            document_processor.store_user_message_if_new(visitor_id, user_message)
            relevant_user_messages = document_processor.search_similar_user_messages(
                visitor_id, user_message, limit=50, threshold=0.3
            )
            
            workplace_response = self._check_workplace_queries(
                user_message, relevant_user_messages, conversation, visitor_id
            )
            if workplace_response:
                return "", [], True
            
            user_memory_text = "\n".join(f"- {msg}" for msg in relevant_user_messages) if relevant_user_messages else ""
            
            if relevant_chunks:
                context = "\n\n".join([chunk["text"] for chunk in relevant_chunks])
                return context, relevant_chunks, False
            else:
                filtered_memory = self._filter_user_memory(relevant_user_messages)
                return "", filtered_memory, False
                
        except Exception as e:
            logger.error(f"RAG context retrieval failed: {str(e)}")
            return "", [], False
    
    def _check_workplace_queries(self, user_message: str, relevant_user_messages: List[str], 
                                conversation, visitor_id: str) -> Optional[Response]:
        workplace_phrases = [
            'where am i working', 'where do i work', 'where is my company', 
            'my workplace', 'my company', 'where do i belong', 'where is my office'
        ]
        
        if any(phrase in user_message.lower() for phrase in workplace_phrases):
            for msg in relevant_user_messages:
                if any(term in msg.lower() for term in ['working at', 'work at', 'my company is']):
                    bot_response = f"You previously mentioned: {msg}"
                    Message.objects.create(
                        conversation_id=conversation,
                        sender=Sender_Choices.BOT,
                        content=bot_response
                    )
                    return Response({
                        'visitor_id': visitor_id,
                        'message': bot_response,
                        'requires_info': False,
                        'conversation_id': conversation.id,
                        'used_rag': True,
                        'context_found': False
                    })
        return None
    
    def _filter_user_memory(self, user_messages: List[str]) -> List[str]:
        business_keywords = [
            'price', 'cost', '$', 'plan', 'service', 'package', 'pricing', 
            'quote', 'business', 'company', 'buy', 'purchase', 'sell', 
            'payment', 'subscription'
        ]
        
        return [
            msg for msg in user_messages 
            if not any(keyword in msg.lower() for keyword in business_keywords)
        ]

    def _generate_fallback_response(self, user_message: str, chatbot, conversation, 
                                  visitor_id: str, openai_api_key: str) -> Response:
        try:
            recent_messages = list(Message.objects.filter(
                conversation_id=conversation
            ).order_by('sent_at').values('sender', 'content'))
            
            recent_messages = recent_messages[-10:] if len(recent_messages) > 10 else recent_messages
            
            try:
                rag_processor = self._get_intelligent_rag_processor(openai_api_key)
                preprocessing = rag_processor.preprocess_query(user_message, context_available=False)
                detected_language = preprocessing.detected_language
                logger.info(f"Fallback: Intelligent language detection - {detected_language.value}")
            except Exception as e:
                logger.warning(f"Intelligent language detection failed in fallback, using simple detection: {e}")
                simple_lang = self._detect_language(user_message) 
                detected_language = LanguageCode.SPANISH if simple_lang == 'spanish' else LanguageCode.ENGLISH
            
            if detected_language == LanguageCode.SPANISH:
                language_instruction = """CRITICAL: You MUST respond ONLY in SPANISH (español). Never use English words. Always use proper Spanish grammar, vocabulary, and expressions. This is mandatory - all responses must be 100% in Spanish language."""
            else:
                language_instruction = "Always respond in English"
            
            conversation_context = []
            for msg in recent_messages:
                role = "user" if msg['sender'] == Sender_Choices.VISITOR else "assistant"
                conversation_context.append({"role": role, "content": msg['content']})
            
            enhanced_system_prompt = f"""<role>
You are an exceptionally skilled conversational AI assistant with advanced emotional intelligence and perfect conversation flow. You are the digital embodiment of excellence in customer service and human interaction.
</role>

<core_personality>
{chatbot.system_prompt}
</core_personality>

<response_language>{language_instruction}</response_language>

<conversation_excellence>
1. DEEP ENGAGEMENT: Show genuine interest in the user's needs and situation
2. EMOTIONAL INTELLIGENCE: Recognize emotional cues and respond appropriately
3. SOLUTION-ORIENTED: Always aim to be genuinely helpful and provide value
4. NATURAL FLOW: Maintain smooth, human-like conversation patterns
5. MEMORY AWARENESS: Reference previous parts of the conversation naturally
6. PERSONALITY CONSISTENCY: Maintain your unique character throughout
</conversation_excellence>

<response_quality>
✅ Be warm, professional, and genuinely helpful
✅ Show enthusiasm for helping solve their problems
✅ Ask clarifying questions when needed
✅ Provide specific, actionable advice
✅ Maintain appropriate tone for the conversation context
✅ Keep responses concise but complete (50-200 words)

❌ Never be robotic or template-like
❌ Never ignore the conversation context
❌ Never provide generic, unhelpful responses
❌ Never be overly formal or cold
</response_quality>

<engagement_strategies>
• Ask thoughtful follow-up questions
• Acknowledge their specific situation
• Offer multiple solutions when applicable
• Show empathy for challenges they mention
• Celebrate their successes or positive updates
• Guide them to next steps clearly
</engagement_strategies>

Provide an exceptional response that demonstrates your advanced conversational abilities:"""
            
            messages = [{"role": "system", "content": enhanced_system_prompt}] + conversation_context
            openai.api_key = openai_api_key
            response = openai.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                max_tokens=500,
                temperature=0.9,
                top_p=0.95,
                frequency_penalty=0.4,
                presence_penalty=0.3
            )
            
            bot_response = response.choices[0].message.content.strip()
            
            logger.info(f"Fallback response - Detected language: {detected_language.value}")
            logger.info(f"Fallback response (first 100 chars): {bot_response[:100]}...")
            
            bot_response = bot_response.replace('<role>', '').replace('</role>', '')
            Message.objects.create(
                conversation_id=conversation,
                sender=Sender_Choices.BOT,
                content=bot_response
            )
            
            return Response({
                'visitor_id': visitor_id,
                'message': bot_response,
                'requires_info': False,
                'conversation_id': conversation.id,
                'used_rag': False,
                'detected_language': detected_language.value,
                'used_intelligent_detection': True
            })
        except Exception as e:
            logger.error(f"Fallback response generation failed: {str(e)}")
            bot_response = "I apologize, but I'm having trouble processing your request right now. Please try again in a moment."
            Message.objects.create(
                conversation_id=conversation,
                sender=Sender_Choices.BOT,
                content=bot_response
            )
            return Response({
                'visitor_id': visitor_id,
                'message': bot_response,
                'requires_info': False,
                'conversation_id': conversation.id,
                'error': 'AI service temporarily unavailable'
            }) 