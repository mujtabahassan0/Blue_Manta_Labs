from datetime import datetime

import pytest

from apps.common.events.types import (
    ChatbotRef,
    ConversationClosedPayload,
    ConversationRef,
    EventType,
    LeadCreatedPayload,
    LeadRef,
    OrganizationRef,
    VisitorIdentifiedPayload,
    VisitorRef,
)


def test_event_type_enum():
    assert EventType.LEAD_CREATED == "lead.created"
    assert EventType.CONVERSATION_CLOSED == "conversation.closed"
    assert EventType.VISITOR_IDENTIFIED == "visitor.identified"


def test_lead_created_payload_valid():
    payload = LeadCreatedPayload(
        event_type=EventType.LEAD_CREATED,
        timestamp=datetime.fromisoformat("2025-07-22T11:25:00+00:00"),
        organization=OrganizationRef(id=12, name="Acme Co"),
        chatbot=ChatbotRef(id=5, name="SupportBot"),
        lead=LeadRef(
            id=345,
            name="John Doe",
            email="john@example.com",
            phone="+1-555-1212",
            status="new",
        ),
    )
    assert payload.lead.email == "john@example.com"


def test_conversation_closed_payload_valid():
    payload = ConversationClosedPayload(
        event_type=EventType.CONVERSATION_CLOSED,
        timestamp=datetime.fromisoformat("2025-07-22T11:27:10+00:00"),
        organization=OrganizationRef(id=12, name="Acme Co"),
        chatbot=ChatbotRef(id=5, name="SupportBot"),
        conversation=ConversationRef(
            id=789,
            ended_at=datetime.fromisoformat("2025-07-22T11:27:00+00:00"),
            transcript_url="https://app.example.com/conversations/789",
        ),
        visitor=VisitorRef(id=990, email="john@example.com", name="John Doe"),
    )
    assert payload.conversation.transcript_url is not None
    assert payload.conversation.transcript_url.startswith("https://")


def test_visitor_identified_payload_valid():
    payload = VisitorIdentifiedPayload(
        event_type=EventType.VISITOR_IDENTIFIED,
        timestamp=datetime.fromisoformat("2025-07-22T11:20:00+00:00"),
        organization=OrganizationRef(id=12, name="Acme Co"),
        chatbot=ChatbotRef(id=5, name="SupportBot"),
        visitor=VisitorRef(
            id=990, session_id="sess_abc123", email="john@example.com", name="John Doe"
        ),
    )
    assert payload.visitor.session_id == "sess_abc123"
