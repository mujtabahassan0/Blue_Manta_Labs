from datetime import datetime, timezone
from typing import Optional
import logging

from apps.accounts.models.organization_models import Organization
from apps.chatbots.models.chatbot import Chatbot
from apps.chatbots.models.conversation import Conversation
from apps.chatbots.models.visitor import Visitor
from apps.common.events.types import (
    ChatbotRef,
    ConversationClosedPayload,
    ConversationRef,
    EventType,
    LeadCreatedPayload,
    LeadRef,
    OrganizationRef,
    VisitorRef,
)
from apps.integrations.services import enqueue_event
from apps.Leads.models import Lead

logger = logging.getLogger(__name__)


def emit_lead_created(lead: Lead, chatbot: Chatbot, organization: Organization) -> None:
    logger.info(
        f"[PIPEDREAM] Emitting lead.created event: "
        f"lead_id={lead.id}, lead_email={getattr(lead, 'email', 'N/A')}, "
        f"chatbot_id={chatbot.id}, org_id={organization.id}"
    )
    
    try:
        payload = LeadCreatedPayload(
            event_type=EventType.LEAD_CREATED,
            timestamp=datetime.now(timezone.utc),
            organization=OrganizationRef(
                id=organization.id, name=getattr(organization, "name", "")
            ),
            chatbot=ChatbotRef(id=chatbot.id, name=getattr(chatbot, "name", "")),
            lead=LeadRef(
                id=lead.id,
                name=getattr(lead, "name", ""),
                email=getattr(lead, "email", ""),
                phone=getattr(lead, "phone", None),
                status=getattr(lead, "status", ""),
            ),
        )
        
        logger.debug(
            f"[PIPEDREAM] Lead.created payload created: "
            f"event_type={payload.event_type}, lead_name='{payload.lead.name}'"
        )

        outbound_event = enqueue_event(organization, payload)
        
        logger.info(
            f"[PIPEDREAM] Lead.created event successfully enqueued: "
            f"outbound_event_id={outbound_event.id}, lead_id={lead.id}"
        )
        
    except Exception as e:
        logger.error(
            f"[PIPEDREAM] Failed to emit lead.created event: "
            f"lead_id={lead.id}, chatbot_id={chatbot.id}, org_id={organization.id}, "
            f"error={str(e)}"
        )
        raise


def emit_conversation_closed(
    conversation: Conversation,
    visitor: Visitor,
    chatbot: Chatbot,
    organization: Organization,
) -> None:
    logger.info(
        f"[PIPEDREAM] Emitting conversation.closed event: "
        f"conversation_id={conversation.id}, visitor_id={visitor.id}, "
        f"chatbot_id={chatbot.id}, org_id={organization.id}"
    )
    
    try:
        payload = ConversationClosedPayload(
            event_type=EventType.CONVERSATION_CLOSED,
            timestamp=datetime.now(timezone.utc),
            organization=OrganizationRef(
                id=organization.id, name=getattr(organization, "name", "")
            ),
            chatbot=ChatbotRef(id=chatbot.id, name=getattr(chatbot, "name", "")),
            conversation=ConversationRef(
                id=conversation.id,
                ended_at=getattr(conversation, "ended_at", None),
                transcript_url=getattr(conversation, "transcript_url", None),
            ),
            visitor=VisitorRef(
                id=visitor.id,
                email=getattr(visitor, "email", None),
                name=getattr(visitor, "name", None),
            ),
        )
        
        logger.debug(
            f"[PIPEDREAM] Conversation.closed payload created: "
            f"event_type={payload.event_type}, ended_at={payload.conversation.ended_at}"
        )

        outbound_event = enqueue_event(organization, payload)
        
        logger.info(
            f"[PIPEDREAM] Conversation.closed event successfully enqueued: "
            f"outbound_event_id={outbound_event.id}, conversation_id={conversation.id}"
        )
        
    except Exception as e:
        logger.error(
            f"[PIPEDREAM] Failed to emit conversation.closed event: "
            f"conversation_id={conversation.id}, visitor_id={visitor.id}, "
            f"chatbot_id={chatbot.id}, org_id={organization.id}, error={str(e)}"
        )
        raise
