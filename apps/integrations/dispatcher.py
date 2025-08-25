from typing import List
import logging

import requests

from django.conf import settings
from django.db import models, transaction
from django.utils import timezone

from apps.common.events.utils import (
    X_EVENT_TYPE,
    X_SIGNATURE,
    dumps_stable_json,
    sign_payload,
)
from apps.integrations.models.outbound_event import OutboundEvent

logger = logging.getLogger(__name__)

WEBHOOK_CONF = getattr(settings, "WEBHOOK_DISPATCHER", {})
TIMEOUT = WEBHOOK_CONF.get("TIMEOUT", 5)
BATCH_SIZE = WEBHOOK_CONF.get("BATCH_SIZE", 100)


def get_pending_events(limit: int = BATCH_SIZE) -> List[OutboundEvent]:
    logger.debug(f"[PIPEDREAM] Fetching pending events with limit: {limit}")
    
    now = timezone.now()
    events = list(
        OutboundEvent.objects.filter(
            status=OutboundEvent.STATUS_PENDING,
        )
        .filter(models.Q(next_retry_at__isnull=True) | models.Q(next_retry_at__lte=now))
        .order_by("created_at")
        .select_related("integration")
        .select_for_update(skip_locked=True)[:limit]
    )
    
    logger.info(f"[PIPEDREAM] Found {len(events)} pending events ready for dispatch")
    if events:
        event_ids = [e.id for e in events]
        logger.debug(f"[PIPEDREAM] Pending event IDs: {event_ids}")
    
    return events


@transaction.atomic
def fetch_batch_ids(limit: int = BATCH_SIZE) -> List[int]:
    logger.debug(f"[PIPEDREAM] Fetching batch IDs with limit: {limit}")
    
    now = timezone.now()
    qs = (
        OutboundEvent.objects.filter(status=OutboundEvent.STATUS_PENDING)
        .filter(models.Q(next_retry_at__isnull=True) | models.Q(next_retry_at__lte=now))
        .order_by("created_at")
        .select_for_update(skip_locked=True)
        .values_list("id", flat=True)[:limit]
    )
    ids = list(qs)
    
    logger.info(f"[PIPEDREAM] Fetched {len(ids)} event IDs for batch processing")
    if ids:
        logger.debug(f"[PIPEDREAM] Batch event IDs: {ids}")
    
    return ids


def dispatch_event(event_id: int) -> None:
    logger.info(f"[PIPEDREAM] Starting dispatch for event ID: {event_id}")
    
    try:
        event = OutboundEvent.objects.select_related("integration").get(id=event_id)
        logger.info(
            f"[PIPEDREAM] Processing event {event.id}: type={event.event_type}, "
            f"org={event.organization_id}, attempts={event.attempts}, "
            f"status={event.status}"
        )
    except OutboundEvent.DoesNotExist:
        logger.warning(f"[PIPEDREAM] Event {event_id} not found - possibly already processed or deleted")
        return
    except Exception as e:
        logger.error(f"[PIPEDREAM] Error retrieving event {event_id}: {str(e)}")
        return
    
    integration = event.integration
    config = integration.config_blob or {}
    url = config.get("url")
    secret = config.get("secret")
    
    logger.debug(
        f"[PIPEDREAM] Event {event.id} integration config: "
        f"integration_id={integration.id}, "
        f"has_url={bool(url)}, "
        f"has_secret={bool(secret)}, "
        f"provider={integration.provider}"
    )
    
    if not url or not secret:
        error_msg = "Missing webhook URL or secret in config"
        logger.error(f"[PIPEDREAM] Event {event.id}: {error_msg}")
        event.mark_attempt(error_msg, code=None, body=None)
        return
    
    try:
        body = dumps_stable_json(event.payload_json)
        sig = sign_payload(secret, body)
        logger.debug(f"[PIPEDREAM] Event {event.id}: payload size={len(body)} bytes, signature generated")
    except Exception as e:
        error_msg = f"Failed to generate payload or signature: {str(e)}"
        logger.error(f"[PIPEDREAM] Event {event.id}: {error_msg}")
        event.mark_attempt(error_msg, code=None, body=None)
        return
    
    headers = {
        "Content-Type": "application/json",
        X_EVENT_TYPE: event.event_type,
        X_SIGNATURE: sig,
    }
    
    logger.info(
        f"[PIPEDREAM] Event {event.id}: Sending HTTP POST to {url[:50]}... "
        f"with event_type={event.event_type}, timeout={TIMEOUT}s"
    )
    
    try:
        resp = requests.post(url, data=body, headers=headers, timeout=TIMEOUT)
        code = resp.status_code
        resp_body = resp.text[:2000] if resp.text else None
        
        logger.info(
            f"[PIPEDREAM] Event {event.id}: HTTP response received - "
            f"status={code}, response_size={len(resp.text) if resp.text else 0} chars"
        )
        
        if 200 <= code < 300:
            logger.info(f"[PIPEDREAM] Event {event.id}: Successfully delivered (HTTP {code})")
            event.mark_delivered(code=code, response_body=resp_body)
        else:
            error_msg = f"HTTP {code}"
            logger.warning(
                f"[PIPEDREAM] Event {event.id}: Delivery failed with {error_msg}, "
                f"will retry if attempts < max_attempts"
            )
            event.mark_attempt(error_msg, code=code, body=resp_body)
            
    except requests.Timeout:
        error_msg = f"Request timeout after {TIMEOUT}s"
        logger.error(f"[PIPEDREAM] Event {event.id}: {error_msg}")
        event.mark_attempt(error_msg, code=None, body=None)
    except requests.ConnectionError as e:
        error_msg = f"Connection error: {str(e)}"
        logger.error(f"[PIPEDREAM] Event {event.id}: {error_msg}")
        event.mark_attempt(error_msg, code=None, body=None)
    except requests.RequestException as e:
        error_msg = f"Request error: {str(e)}"
        logger.error(f"[PIPEDREAM] Event {event.id}: {error_msg}")
        event.mark_attempt(error_msg, code=None, body=None)
    except Exception as e:
        error_msg = f"Unexpected error during HTTP request: {str(e)}"
        logger.error(f"[PIPEDREAM] Event {event.id}: {error_msg}")
        event.mark_attempt(error_msg, code=None, body=None)


def run_batch(limit: int = BATCH_SIZE) -> int:
    logger.info(f"[PIPEDREAM] Starting batch run with limit: {limit}")
    start_time = timezone.now()
    
    try:
        ids = fetch_batch_ids(limit)
        
        if not ids:
            logger.debug("[PIPEDREAM] No events to process in this batch")
            return 0
        
        logger.info(f"[PIPEDREAM] Processing batch of {len(ids)} events")
        
        for i, eid in enumerate(ids, 1):
            logger.debug(f"[PIPEDREAM] Processing event {i}/{len(ids)}: {eid}")
            dispatch_event(eid)
        
        duration = (timezone.now() - start_time).total_seconds()
        logger.info(
            f"[PIPEDREAM] Batch completed: processed {len(ids)} events in {duration:.2f}s "
            f"(avg {duration/len(ids):.2f}s per event)"
        )
        
        return len(ids)
        
    except Exception as e:
        duration = (timezone.now() - start_time).total_seconds()
        logger.error(f"[PIPEDREAM] Batch run failed after {duration:.2f}s: {str(e)}")
        raise
