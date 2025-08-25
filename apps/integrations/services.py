import logging
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple, Union

import requests
from django.conf import settings
from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response

from apps.accounts.models.organization_models import Organization
from apps.accounts.models.admin_models import PlatformAdmins
from apps.accounts.utils import get_organization_from_request
from .models.integration import Integration
from .models.outbound_event import OutboundEvent
from .models.choices import Provider_Choices
from .serializers.calendly import CalendlyEventSerializer

logger = logging.getLogger(__name__)



# TODO: Phase 2 - Use dumps_stable_json for signing: body = dumps_stable_json(payload_model.model_dump(mode="json"))


def save_pipedream_config(
    organization: Organization, url: str, secret: str
) -> Integration:
    """
    Save or update Pipedream webhook configuration for an organization.
    """
    config_blob = {
        "url": url,
        "secret": secret,
    }

    integration, created = Integration.objects.get_or_create(
        organization=organization,
        provider=Provider_Choices.PIPEDREAM,
        defaults={
            "config_blob": config_blob,
            "is_active": True,
            "connected_at": timezone.now(),
        },
    )

    if not created:
        integration.config_blob = config_blob
        integration.is_active = True
        integration.connected_at = timezone.now()
        integration.save(update_fields=["config_blob", "is_active", "connected_at"])

    return integration


def get_pipedream_config(organization: Organization) -> Optional[Dict[str, Any]]:
    """
    Get Pipedream webhook configuration for an organization.
    Returns None if no active integration exists.

    TODO: Ensure only org admins can access this endpoint since it returns the secret.
    """
    # SECURITY: Only allow org admins to access this in API/views.
    try:
        integration = Integration.objects.get(
            organization=organization,
            provider=Provider_Choices.PIPEDREAM,
            is_active=True,
        )
        return integration.config_blob
    except Integration.DoesNotExist:
        return None


def enqueue_event(organization: Organization, event_payload_model) -> OutboundEvent:
    """
    Enqueue an event for delivery to Pipedream webhook.
    Creates an OutboundEvent with status='pending'.
    """
    logger.info(
        f"[PIPEDREAM] Starting event enqueue for organization {organization.id} "
        f"(name: {getattr(organization, 'name', 'N/A')}) "
        f"event_type: {getattr(event_payload_model, 'event_type', 'unknown')}"
    )
    
    # Get the active Pipedream integration
    try:
        integration = Integration.objects.get(
            organization=organization,
            provider=Provider_Choices.PIPEDREAM,
            is_active=True,
        )
        logger.info(
            f"[PIPEDREAM] Found active Pipedream integration {integration.id} for organization {organization.id}"
        )
    except Integration.DoesNotExist:
        error_msg = f"No active Pipedream integration found for organization {organization.id}"
        logger.error(f"[PIPEDREAM] {error_msg}")
        raise ValueError(error_msg)
    except Exception as e:
        logger.error(
            f"[PIPEDREAM] Unexpected error finding integration for organization {organization.id}: {str(e)}"
        )
        raise

    # Serialize the payload to stable JSON, ensuring datetimes are strings
    try:
        if hasattr(event_payload_model, "model_dump"):
            # Use Pydantic v2+ with mode="json" for proper datetime serialization
            payload_json = event_payload_model.model_dump(mode="json")
            logger.debug(f"[PIPEDREAM] Serialized payload using Pydantic model_dump")
        else:
            # Fallback: manually convert datetimes in dict
            import datetime

            def convert(obj):
                if isinstance(obj, dict):
                    return {k: convert(v) for k, v in obj.items()}
                elif isinstance(obj, list):
                    return [convert(i) for i in obj]
                elif isinstance(obj, datetime.datetime):
                    return obj.isoformat()
                return obj

            payload_json = convert(event_payload_model)
            logger.debug(f"[PIPEDREAM] Serialized payload using fallback datetime conversion")
            
        logger.debug(f"[PIPEDREAM] Payload size: {len(str(payload_json))} characters")
    except Exception as e:
        logger.error(f"[PIPEDREAM] Failed to serialize event payload: {str(e)}")
        raise

    # Create the outbound event
    try:
        event_type_value = getattr(event_payload_model, "event_type", None)
        if event_type_value and hasattr(event_type_value, "value"):
            event_type_str = event_type_value.value
        else:
            event_type_str = str(event_type_value) if event_type_value else None
            
        logger.debug(f"[PIPEDREAM] Creating OutboundEvent with event_type: {event_type_str}")
        
        outbound_event = OutboundEvent.objects.create(
            organization=organization,
            integration=integration,
            event_type=event_type_str,
            payload_json=payload_json,
            status=OutboundEvent.STATUS_PENDING,
        )
        
        logger.info(
            f"[PIPEDREAM] Successfully created OutboundEvent {outbound_event.id} "
            f"for organization {organization.id}, event_type: {event_type_str}, "
            f"status: {outbound_event.status}"
        )
        
        return outbound_event
        
    except Exception as e:
        logger.error(
            f"[PIPEDREAM] Failed to create OutboundEvent for organization {organization.id}: {str(e)}"
        )
        raise


# TODO: Phase 2+ - Add dispatcher logic to process pending events

# Calendly Services
class CalendlyService:
    """Service class for Calendly integration business logic"""

    @staticmethod
    def get_events_params(
        request, integration: Integration
    ) -> Tuple[Dict[str, Any], Any, Any]:
        """Get parameters for events API call"""
        days_ahead = int(request.query_params.get("days_ahead", 30))
        days_behind = int(request.query_params.get("days_behind", 0))
        start_date = timezone.now() - timedelta(days=days_behind)
        end_date = start_date + timedelta(days=days_ahead + days_behind)

        params = {
            "user": integration.config_blob["user_uri"],
            "min_start_time": start_date.isoformat(),
            "max_start_time": end_date.isoformat(),
        }

        status_filter = request.query_params.get("status")
        if status_filter:
            params["status"] = status_filter

        return params, start_date, end_date

    @staticmethod
    def organize_events_by_date(
        events_data: List[Dict], start_date, end_date
    ) -> List[Dict]:
        """Organize events by date for calendar display"""
        events_by_date: Dict[str, Any] = {}
        current_date = start_date

        while current_date <= end_date:
            date_str = current_date.date().isoformat()
            events_by_date[date_str] = {
                "date": date_str,
                "has_events": False,
                "events": [],
            }
            current_date += timedelta(days=1)

        for event in events_data:
            event_date = (
                datetime.fromisoformat(event["start_time"].replace("Z", "+00:00"))
                .date()
                .isoformat()
            )
            if event_date in events_by_date:
                events_by_date[event_date]["has_events"] = True
                events_by_date[event_date]["events"].append(
                    CalendlyEventSerializer(event).data
                )

        dates_list = list(events_by_date.values())
        dates_list.sort(key=lambda x: str(x["date"]))
        return dates_list

    @staticmethod
    def handle_http_error(
        error: requests.exceptions.HTTPError, integration: Integration
    ) -> Response:
        """Handle HTTP errors from Calendly API"""
        if error.response.status_code == 401:
            try:
                integration.refresh_access_token()
                return Response(
                    {
                        "message": "Token was expired and has been refreshed. Please try the request again.",
                        "token_refreshed": True,
                    },
                    status=status.HTTP_202_ACCEPTED,
                )
            except Exception as refresh_error:
                return Response(
                    {
                        "error": "Access token expired and refresh failed. Please reconnect to Calendly.",
                        "requires_reconnection": True,
                        "details": str(refresh_error),
                    },
                    status=status.HTTP_401_UNAUTHORIZED,
                )
        else:
            return Response(
                {"error": f"Failed to fetch Calendly events: {str(error)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @staticmethod
    def validate_cancellation_permissions(
        meeting_resource: Dict, current_user_uri: str
    ) -> Optional[Response]:
        """Validate user has permission to cancel meeting"""
        meeting_memberships = meeting_resource.get("event_memberships", [])

        can_cancel = any(
            membership.get("user") == current_user_uri
            for membership in meeting_memberships
        )

        if not can_cancel:
            return Response(
                {
                    "error": "You can only cancel meetings where you are the host",
                    "meeting_host": meeting_memberships[0].get("user")
                    if meeting_memberships
                    else "Unknown",
                    "current_user": current_user_uri,
                    "suggestion": "Make sure you are using the access token of the meeting host",
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        return None

    @staticmethod
    def handle_reschedule_request(
        meeting_resource: Dict, headers: Dict, new_start_time, new_end_time
    ) -> Dict[str, Any]:
        """Handle meeting reschedule request"""
        try:
            event_type_uri = meeting_resource.get("event_type")
            if not event_type_uri:
                raise ValueError("Event type URI not found in meeting resource")

            event_type_response = requests.get(event_type_uri, headers=headers)
            event_type_response.raise_for_status()
            event_type_data = event_type_response.json()

            scheduling_link_url = "https://api.calendly.com/scheduling_links"
            scheduling_link_data = {
                "owner": event_type_uri,
                "max_event_count": 1,
                "owner_type": "EventType",
            }

            scheduling_link_response = requests.post(
                scheduling_link_url, headers=headers, json=scheduling_link_data
            )
            scheduling_link_response.raise_for_status()
            scheduling_link = scheduling_link_response.json()["resource"]

            return {
                "rescheduled": True,
                "new_meeting_scheduling_link": scheduling_link["booking_url"],
                "new_meeting_details": {
                    "requested_start_time": new_start_time.isoformat(),
                    "requested_end_time": new_end_time.isoformat(),
                    "event_type_name": event_type_data.get("resource", {}).get("name"),
                    "event_type_uri": event_type_uri,
                },
                "instructions": "Use the scheduling link above to book the new meeting at the requested time. The original meeting has been cancelled.",
                "note": "Calendly API has limitations for programmatic meeting creation. The scheduling link allows manual booking with the same event type.",
            }
        except requests.exceptions.RequestException as e:
            return {
                "rescheduled": False,
                "reschedule_error": f"Failed to create new meeting: {str(e)}",
                "note": "Meeting was cancelled but new meeting creation failed. Please manually create a new booking.",
            }

    @staticmethod
    def handle_cancellation_error(
        error: requests.exceptions.HTTPError
    ) -> Response:
        """Handle cancellation errors"""
        error_detail = ""
        if hasattr(error, "response") and error.response.text:
            try:
                error_detail = error.response.json()
            except (ValueError, TypeError):
                error_detail = error.response.text

        if error.response.status_code == 404:
            return Response(
                {
                    "error": "Meeting not found or already cancelled",
                    "details": error_detail,
                },
                status=status.HTTP_404_NOT_FOUND,
            )
        elif error.response.status_code == 403:
            return Response(
                {
                    "error": "You do not have permission to cancel this meeting",
                    "details": error_detail,
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        else:
            return Response(
                {
                    "error": f"Failed to cancel meeting: {str(error)}",
                    "details": error_detail,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

    @staticmethod
    def build_one_off_event_data(validated_data: Dict, integration) -> Dict:
        """Build data for one-off event creation"""
        start_date = datetime.now()
        days_available = validated_data.get("days_available", 30)
        end_date = start_date + timedelta(days=days_available)

        return {
            "host": integration.config_blob["user_uri"],
            "name": validated_data["name"],
            "duration": validated_data["duration"],
            "date_setting": {
                "type": "date_range",
                "start_date": start_date.strftime("%Y-%m-%d"),
                "end_date": end_date.strftime("%Y-%m-%d"),
            },
        }

    @staticmethod
    def create_one_off_event_type(
        validated_data: Dict, headers: Dict, integration
    ) -> Response:
        """Create one-off event type in Calendly"""
        one_off_data = CalendlyService.build_one_off_event_data(validated_data, integration)
        one_off_url = "https://api.calendly.com/one_off_event_types"
        response = requests.post(one_off_url, headers=headers, json=one_off_data)

        if response.status_code == 201:
            created_event_type = response.json()["resource"]
            return Response(
                {
                    "uri": created_event_type["uri"],
                    "name": created_event_type["name"],
                    "description": validated_data.get("description", ""),
                    "duration": created_event_type["duration"],
                    "kind": "one_off",
                    "color": validated_data.get("color", "#0069ff"),
                    "active": True,
                    "booking_method": "instant",
                    "location_type": validated_data.get("location_type", "ask_invitee"),
                    "location_details": validated_data.get("location_details"),
                    "scheduling_url": created_event_type["scheduling_url"],
                    "created_at": created_event_type.get("created_at"),
                    "updated_at": created_event_type.get("updated_at"),
                    "date_setting": created_event_type.get("date_setting"),
                    "note": "This is a one-off event type (30-day availability) due to Calendly API limitations. Regular event types must be created manually in Calendly.",
                },
                status=status.HTTP_201_CREATED,
            )
        else:
            error_data = response.json() if response.content else {}
            return Response(
                {
                    "error": "Failed to create one-off event type",
                    "details": error_data,
                    "calendly_status": response.status_code,
                    "note": "Calendly API v2 only supports one-off event types via API. Regular event types must be created manually in Calendly.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )


class CalendlyAvailabilityService:
    """Service class for Calendly availability operations"""

    @staticmethod
    def process_calendly_slot(
        slot: Dict, event_type_data: Dict
    ) -> Optional[Dict]:
        """Process individual Calendly slot"""
        try:
            slot_start_time = slot.get("start_time") or slot.get("start")
            slot_end_time = slot.get("end_time") or slot.get("end")

            if not slot_start_time:
                logger.warning("Skipping slot due to missing start_time")
                return None

            if not slot_end_time:
                duration_minutes = event_type_data.get("duration", 30)
                slot_start = datetime.fromisoformat(
                    slot_start_time.replace("Z", "+00:00")
                )
                slot_end = slot_start + timedelta(minutes=duration_minutes)
                slot_end_time = slot_end.isoformat()
            else:
                slot_start = datetime.fromisoformat(
                    slot_start_time.replace("Z", "+00:00")
                )
                slot_end = datetime.fromisoformat(slot_end_time.replace("Z", "+00:00"))
                duration_minutes = int((slot_end - slot_start).total_seconds() / 60)

            slot_status = slot.get("status", "available")

            return {
                "start_time": slot_start_time,
                "end_time": slot_end_time,
                "duration_minutes": duration_minutes,
                "date": slot_start.date().isoformat(),
                "time_slot": f"{slot_start.strftime('%H:%M')} - {slot_end.strftime('%H:%M')}",
                "status": slot_status,
            }
        except (KeyError, ValueError, TypeError) as e:
            logger.error(f"Error processing slot {slot}: {e}")
            return None

    @staticmethod
    def generate_possible_slots(
        earliest, latest, duration_minutes: int
    ) -> List[Dict]:
        """Generate all possible time slots in a range"""
        possible_slots = []
        current = earliest

        while current + timedelta(minutes=duration_minutes) <= latest:
            slot_start = current
            slot_end = current + timedelta(minutes=duration_minutes)
            slot_start_str = slot_start.replace(tzinfo=None).isoformat() + "Z"
            slot_end_str = slot_end.replace(tzinfo=None).isoformat() + "Z"

            possible_slots.append(
                {
                    "start_time": slot_start_str,
                    "end_time": slot_end_str,
                    "duration_minutes": duration_minutes,
                    "date": slot_start.date().isoformat(),
                    "time_slot": f"{slot_start.strftime('%H:%M')} - {slot_end.strftime('%H:%M')}",
                }
            )
            current = slot_end

        return possible_slots

    @staticmethod
    def organize_slots_by_date(
        available_slots: List[Dict]
    ) -> Dict[str, List[Dict]]:
        """Organize slots by date"""
        slots_by_date: Dict[str, List[Dict]] = {}

        for slot in available_slots:
            date = slot["date"]
            if date not in slots_by_date:
                slots_by_date[date] = []
            slots_by_date[date].append(slot)

        for date in slots_by_date:
            slots_by_date[date].sort(key=lambda x: x["start_time"])

        return slots_by_date

    @staticmethod
    def process_available_slots(
        available_times_data: Dict, event_type_data: Dict
    ) -> Tuple[List[Dict], set]:
        """Process available slots data from Calendly"""
        all_slots = []
        available_slots_set = set()

        for slot in available_times_data.get("collection", []):
            processed_slot = CalendlyAvailabilityService.process_calendly_slot(slot, event_type_data)

            if processed_slot:
                all_slots.append(processed_slot)
                normalized_start = (
                    processed_slot["start_time"]
                    if processed_slot["start_time"].endswith("Z")
                    else processed_slot["start_time"].replace("+00:00", "Z")
                )
                normalized_end = (
                    processed_slot["end_time"]
                    if processed_slot["end_time"].endswith("Z")
                    else processed_slot["end_time"].replace("+00:00", "Z")
                )
                available_slots_set.add((normalized_start, normalized_end))

        return all_slots, available_slots_set

    @staticmethod
    def process_available_times_response(
        all_slots: List[Dict],
        start_time,
        end_time,
        available_slots_set: set,
        event_type_data: Dict,
        event_type_uri: str,
        integration,
        response,
    ) -> Dict:
        """Process and format available times response"""
        if all_slots:
            earliest = min(
                datetime.fromisoformat(s["start_time"].replace("Z", "+00:00"))
                for s in all_slots
            )
            latest = max(
                datetime.fromisoformat(s["end_time"].replace("Z", "+00:00"))
                for s in all_slots
            )
        else:
            earliest = start_time
            latest = end_time

        duration_minutes = event_type_data.get("duration", 30)
        possible_slots = CalendlyAvailabilityService.generate_possible_slots(
            earliest, latest, duration_minutes
        )

        booked_slots = []
        for slot in possible_slots:
            if (slot["start_time"], slot["end_time"]) not in available_slots_set:
                slot["status"] = "booked"
                booked_slots.append(slot)

        available_slots = [s for s in all_slots if s["status"] == "available"]
        slots_by_date = CalendlyAvailabilityService.organize_slots_by_date(available_slots)

        return {
            "event_type": {
                "uri": event_type_uri,
                "name": event_type_data["name"],
                "description": event_type_data.get("description"),
                "duration": event_type_data["duration"],
                "scheduling_url": event_type_data["scheduling_url"],
            },
            "date_range": {
                "start_time": start_time.isoformat()
                if hasattr(start_time, "isoformat")
                else str(start_time),
                "end_time": end_time.isoformat()
                if hasattr(end_time, "isoformat")
                else str(end_time),
                "days_requested": (end_time - start_time).days + 1,
            },
            "available_slots": available_slots,
            "booked_slots": booked_slots,
            "slots_by_date": slots_by_date,
            "total_available_slots": len(available_slots),
            "connected_user": {
                "name": integration.config_blob.get("user_name"),
                "uri": integration.config_blob.get("user_uri"),
            },
            "debug_info": {
                "calendly_response_status": response.status_code,
                "calendly_response_collection_count": len(
                    response.json().get("collection", [])
                ),
            },
        }

    @staticmethod
    def fetch_calendly_available_times(
        event_type_uri: str, start_time, end_time, headers: Dict
    ) -> Dict:
        """Fetch available times from Calendly API"""
        available_times_url = "https://api.calendly.com/event_type_available_times"
        params = {
            "event_type": event_type_uri,
            "start_time": start_time.isoformat(),
            "end_time": end_time.isoformat(),
        }

        logger.info(f"Making request to Calendly API: {available_times_url}")
        logger.debug(f"Params: {params}")

        response = requests.get(available_times_url, headers=headers, params=params)

        logger.info(f"Calendly API Response Status: {response.status_code}")
        logger.debug(f"Calendly API Response: {response.text}")

        response.raise_for_status()
        return response.json()

    @staticmethod
    def validate_available_times_input(
        start_time, end_time
    ) -> Optional[Response]:
        """Validate available times input parameters"""
        date_diff = (end_time - start_time).days
        if date_diff > 7:
            return Response(
                {"error": "Date range cannot exceed 7 days"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if start_time <= timezone.now():
            return Response(
                {"error": "Start time must be in the future"},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return None

    @staticmethod
    def setup_available_times_integration(
        request
    ) -> Tuple[Optional[Integration], Optional[Response], Dict]:
        """Setup integration for available times API"""
        organization, error_response = get_organization_from_request(request)
        if error_response:
            return None, error_response, {}

        try:
            integration = Integration.objects.get(
                organization=organization,
                provider=Provider_Choices.CALENDLY,
                is_active=True,
            )
            headers = {
                "Authorization": f"Bearer {integration.get_access_token()}",
                "Content-Type": "application/json",
            }
            return integration, None, headers
        except Integration.DoesNotExist:
            return (
                None,
                Response(
                    {"error": "Calendly integration not found"},
                    status=status.HTTP_404_NOT_FOUND,
                ),
                {},
            )

    @staticmethod
    def handle_available_times_error(
        error: requests.exceptions.HTTPError
    ) -> Response:
        """Handle available times API errors"""
        error_detail = ""
        if hasattr(error, "response") and error.response.text:
            try:
                error_detail = error.response.json()
            except (ValueError, TypeError):
                error_detail = error.response.text

        if error.response.status_code == 404:
            return Response(
                {"error": "Event type not found", "details": error_detail},
                status=status.HTTP_404_NOT_FOUND,
            )
        elif error.response.status_code == 422:
            return Response(
                {
                    "error": "Invalid date range or parameters",
                    "details": error_detail,
                },
                status=status.HTTP_422_UNPROCESSABLE_ENTITY,
            )
        else:
            return Response(
                {
                    "error": f"Failed to get available times: {str(error)}",
                    "details": error_detail,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )



# Utility Services
class IntegrationUtilService:
    """Service class for integration utilities"""

    @staticmethod
    def log_user_info(request) -> None:
        """Log user information for debugging"""
        if isinstance(request.user, PlatformAdmins):
            logger.info(
                f"Authenticated user is Platform Admin: id={request.user.id}, "
                f"email={getattr(request.user, 'email', None)}"
            )
        elif isinstance(request.user, Organization):
            logger.info(
                f"Authenticated user is Organization: id={request.user.id}, "
                f"contact_email={getattr(request.user, 'contact_email', None)}"
            )
        else:
            logger.warning(f"Authenticated user is unknown type: {type(request.user)}")
