import logging
from celery import shared_task
from django.utils import timezone
from datetime import timedelta

logger = logging.getLogger(__name__)


@shared_task
def end_inactive_conversations():
    logger.info("[CONVERSATION] Starting end_inactive_conversations task")
    
    try:
        from .models import Conversation
        
        cutoff_time = timezone.now() - timedelta(minutes=30)
        
        logger.debug(f"[CONVERSATION] Looking for conversations inactive since before {cutoff_time}")
        
        inactive_conversations = Conversation.objects.filter(
            ended_at__isnull=True,
            last_activity_at__lt=cutoff_time
        )
        
        conversation_count = inactive_conversations.count()
        logger.info(f"[CONVERSATION] Found {conversation_count} inactive conversations to end")
        
        updated_count = 0
        for conversation in inactive_conversations:
            conversation.ended_at = conversation.last_activity_at + timedelta(minutes=30)
            conversation.save(update_fields=['ended_at'])
            updated_count += 1
            
            logger.debug(f"[CONVERSATION] Ended conversation {conversation.id} (last activity: {conversation.last_activity_at})")
            
        if updated_count > 0:
            logger.info(f"[CONVERSATION] Successfully ended {updated_count} inactive conversations")
        else:
            logger.debug("[CONVERSATION] No inactive conversations found to end")
            
        return updated_count
        
    except Exception as e:
        logger.error(f"[CONVERSATION] Error ending inactive conversations: {str(e)}")
        raise