import logging
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple, Union

import requests
from cryptography.fernet import Fernet
from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response

from apps.accounts.models.organization_models import Organization
from apps.accounts.models.admin_models import PlatformAdmins
from apps.accounts.utils import get_organization_from_request

logger = logging.getLogger(__name__)


def backoff_minutes(attempt: int) -> int:
    """
    Calculate exponential backoff delay in minutes for webhook retries.
    
    Args:
        attempt: The current attempt number (1-based)
        
    Returns:
        Number of minutes to wait before next retry
    """
    if attempt <= 1:
        delay = 1  # 1 minute for first retry
    elif attempt == 2:
        delay = 5  # 5 minutes for second retry
    elif attempt == 3:
        delay = 15  # 15 minutes for third retry
    else:
        # Exponential backoff: 2^(attempt-3) * 15 minutes, capped at 24 hours
        delay = min(15 * (2 ** (attempt - 3)), 24 * 60)
    
    logger.debug(f"[PIPEDREAM] Calculated backoff delay: attempt={attempt}, delay={delay} minutes")
    return delay


def build_location_config(
    location_type: str, location_details: Optional[str] = None
) -> Dict[str, str]:
    """Build location configuration for Calendly events"""
    location_mapping = {
        "ask_invitee": {"type": "ask_invitee"},
        "phone": {"type": "phone"},
        "video": {"type": "zoom"},
        "in_person": {
            "type": "physical",
            "location": location_details or "To be determined",
        },
        "custom": {"type": "custom", "location": location_details or ""},
    }

    return location_mapping.get(location_type, {"type": "ask_invitee"})


def get_fernet_key() -> bytes:
    key = getattr(settings, "FERNET_KEY", None)
    if key is None:
        encryption_key = getattr(settings, "ENCRYPTION_KEY", None)
        if encryption_key:
            key = (
                encryption_key.encode()
                if isinstance(encryption_key, str)
                else encryption_key
            )
        else:
            raise ValueError(
                "Neither FERNET_KEY nor ENCRYPTION_KEY is configured in settings"
            )

    if isinstance(key, str):
        return key.encode()
    return key


def encrypt_token(token: str) -> str:
    if not token:
        return ""

    try:
        f = Fernet(get_fernet_key())
        return f.encrypt(token.encode()).decode()
    except Exception as e:
        print(f"Encryption error: {e}")
        raise


def decrypt_token(token: str) -> str:
    if not token:
        return ""

    try:
        f = Fernet(get_fernet_key())
        return f.decrypt(token.encode()).decode()
    except Exception as e:
        print(f"Decryption error: {e}")
        raise


def is_token_expired(expires_at, provider: str) -> bool:
    """
    Check if the access token is expired
    
    Args:
        expires_at: The expiration datetime
        provider: The integration provider
        
    Returns:
        True if token is expired, False otherwise
    """
    if provider == "pipedream_webhook":
        return False  # Webhooks don't use tokens
    if not expires_at:
        return True
    return timezone.now() >= expires_at


def refresh_calendly_token(refresh_token: str) -> Dict[str, Any]:
    """
    Refresh Calendly access token using refresh token
    
    Args:
        refresh_token: The refresh token to use
        
    Returns:
        Dictionary containing the new token information
        
    Raises:
        Exception: If token refresh fails
    """
    token_url = "https://auth.calendly.com/oauth/token"
    token_data = {
        "client_id": os.getenv("CALENDLY_CLIENT_ID"),
        "client_secret": os.getenv("CALENDLY_CLIENT_SECRET"),
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }

    try:
        import requests
        response = requests.post(token_url, data=token_data, timeout=30)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        raise Exception(f"Failed to refresh Calendly token: {str(e)}")


def truncate_response_body(body: str, max_length: int = 2000) -> str:
    """
    Truncate response body safely for database storage
    
    Args:
        body: The response body to truncate
        max_length: Maximum length before truncation
        
    Returns:
        Truncated response body
    """
    if not body:
        return ""
    if len(body) > max_length:
        return body[:max_length-10] + "...(truncated)"
    return body


def get_max_attempts() -> int:
    """
    Get maximum attempts for webhook retries from settings
    
    Returns:
        Maximum number of attempts
    """
    return getattr(settings, "WEBHOOK_DISPATCHER", {}).get("MAX_ATTEMPTS", 8)


def calculate_next_retry_time(attempts: int) -> datetime:
    """
    Calculate the next retry time based on current attempts
    
    Args:
        attempts: Current number of attempts
        
    Returns:
        Next retry datetime
    """
    retry_minutes = backoff_minutes(attempts)
    return timezone.now() + timedelta(minutes=retry_minutes) 