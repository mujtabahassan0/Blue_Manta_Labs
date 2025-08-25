from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, field_validator, model_validator

from apps.common.events.utils import MODEL_CONFIG, PAYLOAD_VERSION, ensure_utc


# --- Event Type Enum ---
class EventType(str, Enum):
    LEAD_CREATED = "lead.created"
    CONVERSATION_CLOSED = "conversation.closed"
    VISITOR_IDENTIFIED = "visitor.identified"  # Optional/stub


# --- Strict Base Model ---
class StrictBaseModel(BaseModel):
    model_config = MODEL_CONFIG


# --- Reference Models ---
class OrganizationRef(StrictBaseModel):
    id: int
    name: str


class ChatbotRef(StrictBaseModel):
    id: int
    name: str


class LeadRef(StrictBaseModel):
    id: int
    name: str
    email: str
    phone: Optional[str] = None
    status: str


class ConversationRef(StrictBaseModel):
    id: int
    ended_at: Optional[datetime] = None
    transcript_url: Optional[str] = None

    @field_validator("ended_at")
    @classmethod
    def _ensure_utc(cls, v: Optional[datetime]) -> Optional[datetime]:
        if v is not None:
            return ensure_utc(v)
        return v


class VisitorRef(StrictBaseModel):
    id: int
    email: Optional[str] = None
    name: Optional[str] = None
    session_id: Optional[str] = None


# --- Base Event Payload ---
class BaseEventPayload(StrictBaseModel):
    event_type: EventType
    timestamp: datetime
    organization: OrganizationRef
    chatbot: ChatbotRef
    payload_version: int = PAYLOAD_VERSION

    @field_validator("timestamp")
    @classmethod
    def _ensure_utc(cls, v: datetime) -> datetime:
        return ensure_utc(v)


# --- Event Payloads ---
class LeadCreatedPayload(BaseEventPayload):
    lead: LeadRef

    @model_validator(mode="after")
    def _check_type(self):
        if self.event_type != EventType.LEAD_CREATED:
            raise ValueError("event_type must be lead.created for LeadCreatedPayload")
        return self


class ConversationClosedPayload(BaseEventPayload):
    conversation: ConversationRef
    visitor: VisitorRef

    @model_validator(mode="after")
    def _check_type(self):
        if self.event_type != EventType.CONVERSATION_CLOSED:
            raise ValueError(
                "event_type must be conversation.closed for ConversationClosedPayload"
            )
        return self


class VisitorIdentifiedPayload(BaseEventPayload):
    visitor: VisitorRef

    @model_validator(mode="after")
    def _check_type(self):
        if self.event_type != EventType.VISITOR_IDENTIFIED:
            raise ValueError(
                "event_type must be visitor.identified for VisitorIdentifiedPayload"
            )
        return self


# TODO: Phase 1+ dispatcher, DB logic, etc. will be added here.
