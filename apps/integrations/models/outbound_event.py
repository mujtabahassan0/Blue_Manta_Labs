from datetime import timedelta
from typing import Optional

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.accounts.models.organization_models import Organization
from .integration import Integration
from ..utils import backoff_minutes, truncate_response_body, get_max_attempts, calculate_next_retry_time


class OutboundEvent(models.Model):
    """Represents an outbound event to be sent to an integration (e.g., Pipedream webhook)."""

    STATUS_PENDING = "pending"
    STATUS_DELIVERED = "delivered"
    STATUS_FAILED = "failed"
    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_DELIVERED, "Delivered"),
        (STATUS_FAILED, "Failed"),
    ]
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    integration = models.ForeignKey(Integration, on_delete=models.CASCADE)
    event_type = models.CharField(max_length=64)
    payload_json = models.JSONField()
    status = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default=STATUS_PENDING
    )
    attempts = models.IntegerField(default=0)
    last_attempt_at = models.DateTimeField(null=True, blank=True)
    last_error = models.TextField(null=True, blank=True)
    response_code = models.IntegerField(null=True, blank=True)
    response_body = models.TextField(null=True, blank=True)
    next_retry_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["status", "next_retry_at"]),
            models.Index(fields=["organization", "created_at"]),
        ]
        verbose_name = "Outbound Event"
        verbose_name_plural = "Outbound Events"

    def mark_attempt(
        self, error=None, code: Optional[int] = None, body: Optional[str] = None
    ):
        """Mark an attempt and determine if should retry or fail"""
        import logging
        logger = logging.getLogger(__name__)
        
        previous_attempts = self.attempts
        self.attempts += 1
        self.last_attempt_at = timezone.now()
        self.response_code = code

        # Truncate response_body safely
        self.response_body = truncate_response_body(body) if body else None
        self.last_error = error[:2000] if error else None

        max_attempts = get_max_attempts()
        
        logger.info(
            f"[PIPEDREAM] Event {self.id} attempt {self.attempts}/{max_attempts}: "
            f"org={self.organization_id}, type={self.event_type}, "
            f"error='{error}', code={code}"
        )
        
        if self.attempts >= max_attempts:
            self.status = self.STATUS_FAILED
            self.next_retry_at = None
            logger.warning(
                f"[PIPEDREAM] Event {self.id} FAILED after {self.attempts} attempts: "
                f"final_error='{error}', final_code={code}"
            )
        else:
            self.status = self.STATUS_PENDING
            self.next_retry_at = calculate_next_retry_time(self.attempts)
            logger.info(
                f"[PIPEDREAM] Event {self.id} will retry in {backoff_minutes(self.attempts)} minutes "
                f"(next_retry_at: {self.next_retry_at})"
            )

        self.save(
            update_fields=[
                "status",
                "attempts",
                "last_attempt_at",
                "response_code",
                "response_body",
                "last_error",
                "next_retry_at",
            ]
        )
        
        logger.debug(
            f"[PIPEDREAM] Event {self.id} saved with status='{self.status}', "
            f"attempts={self.attempts}, next_retry_at={self.next_retry_at}"
        )

    def mark_delivered(
        self, code: Optional[int] = None, response_body: Optional[str] = None
    ):
        """Mark event as successfully delivered"""
        import logging
        logger = logging.getLogger(__name__)
        
        logger.info(
            f"[PIPEDREAM] Event {self.id} DELIVERED successfully: "
            f"org={self.organization_id}, type={self.event_type}, "
            f"attempts={self.attempts + 1}, code={code}"
        )
        
        self.status = self.STATUS_DELIVERED
        self.response_code = code
        self.response_body = truncate_response_body(response_body) if response_body else None
        self.last_attempt_at = timezone.now()
        
        self.save(
            update_fields=[
                "status",
                "response_code",
                "response_body",
                "last_attempt_at",
            ]
        )
        
        logger.debug(
            f"[PIPEDREAM] Event {self.id} marked as delivered and saved to database"
        )

    def __str__(self):
        return f"{self.event_type} for {self.organization} (status: {self.status})" 