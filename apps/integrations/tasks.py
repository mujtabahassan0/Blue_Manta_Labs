import logging
from celery import shared_task
from django.utils import timezone

from .dispatcher import BATCH_SIZE, run_batch

logger = logging.getLogger(__name__)


@shared_task
def run_webhook_dispatcher():
    """
    Celery task to process pending webhook events.
    Runs continuously until no more events are found.
    """
    logger.info("[PIPEDREAM] Starting webhook dispatcher task")
    task_start_time = timezone.now()
    
    processed = 0
    batch_count = 0
    
    try:
        while True:
            batch_count += 1
            logger.debug(f"[PIPEDREAM] Starting batch {batch_count}")
            
            n = run_batch(BATCH_SIZE)
            processed += n
            
            logger.debug(f"[PIPEDREAM] Batch {batch_count} processed {n} events")
            
            if n == 0:
                logger.debug("[PIPEDREAM] No more events to process, stopping task")
                break
        
        task_duration = (timezone.now() - task_start_time).total_seconds()
        
        if processed > 0:
            logger.info(
                f"[PIPEDREAM] Task completed successfully: "
                f"processed {processed} events in {batch_count} batches, "
                f"duration: {task_duration:.2f}s"
            )
        else:
            logger.debug(f"[PIPEDREAM] Task completed: no events to process (duration: {task_duration:.2f}s)")
        
        return processed
        
    except Exception as e:
        task_duration = (timezone.now() - task_start_time).total_seconds()
        logger.error(
            f"[PIPEDREAM] Task failed after {task_duration:.2f}s, "
            f"processed {processed} events in {batch_count} batches before error: {str(e)}"
        )
        raise
