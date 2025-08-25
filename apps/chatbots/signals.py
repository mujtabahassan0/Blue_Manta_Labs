from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from .models import Message, Conversation, Sender_Choices
import logging

logger = logging.getLogger(__name__)

@receiver(post_save, sender=Message)
def update_conversation_activity(sender, instance, created, **kwargs):
    if created and instance.sender == Sender_Choices.VISITOR:
        try:
            conversation = instance.conversation_id
            if conversation.ended_at is None:
                conversation.last_activity_at = instance.sent_at
                conversation.save(update_fields=['last_activity_at'])
                
                logger.debug(f"Updated conversation {conversation.id} last_activity_at to {instance.sent_at}")
            else:
                logger.debug(f"Skipped updating ended conversation {conversation.id}")
                
        except Exception as e:
            logger.error(f"Error updating conversation activity for message {instance.id}: {str(e)}") 