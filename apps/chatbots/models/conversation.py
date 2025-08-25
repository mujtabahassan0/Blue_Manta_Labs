from django.db import models
from django.utils.translation import gettext_lazy as _
from django.utils import timezone
from .chatbot import Chatbot


class Conversation_Status_Choices(models.TextChoices):
    APPOINTMENT_REQUEST = "appointment_request"
    PRICING = "pricing"
    FAQ = "faq"
    FOLLOW_UP_NEEDED = "follow_up_needed"
    GENERAL_INQUIRY = "general_inquiry"


class Conversation(models.Model):
    chatbot_id = models.ForeignKey(Chatbot, on_delete=models.CASCADE)
    visitor_id = models.CharField(max_length=255)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    last_activity_at = models.DateTimeField(default=timezone.now)  # Will be updated manually when visitor sends messages
    status = models.CharField(
        max_length=255, 
        choices=Conversation_Status_Choices.choices,
        default=Conversation_Status_Choices.GENERAL_INQUIRY
    )

    class Meta:
        verbose_name = _("Conversation")
        verbose_name_plural = _("Conversations")
        db_table = "conversations" 