import logging
import os
from datetime import timedelta

import requests
from dotenv import load_dotenv
from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from django.conf import settings
from django.utils import timezone

from apps.accounts.models.organization_models import Organization
from apps.accounts.models.admin_models import PlatformAdmins

from ..models.integration import Integration
from ..models.choices import Provider_Choices
from ..serializers.calendly import (
    CalendlyAuthSerializer,
    CalendlyAvailableTimesSerializer,
    CalendlyCancelRescheduleSerializer,
    CalendlyCreateEventTypeSerializer,
)
from ..serializers.integration import IntegrationSerializer
from apps.accounts.utils import get_organization_from_request
from ..services import (
    CalendlyService,
    CalendlyAvailabilityService,
    IntegrationUtilService,
)

load_dotenv()

logger = logging.getLogger(__name__)


class CalendlyIntegrationViewSet(viewsets.ModelViewSet):
    serializer_class = IntegrationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        if isinstance(self.request.user, PlatformAdmins):
            org_id = self.request.query_params.get("organization_id")
            if not org_id:
                return Integration.objects.none()
            try:
                organization = Organization.objects.get(id=org_id)
                return Integration.objects.filter(
                    organization=organization, provider=Provider_Choices.CALENDLY
                )
            except Organization.DoesNotExist:
                return Integration.objects.none()
        elif isinstance(self.request.user, Organization):
            return Integration.objects.filter(
                organization=self.request.user, provider=Provider_Choices.CALENDLY
            )
        else:
            return Integration.objects.none()

    @action(detail=False, methods=["post"])
    def connect(self, request):
        serializer = CalendlyAuthSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        print(f"Received code: {serializer.validated_data['code'][:10]}...")
        print(f"Client ID configured: {bool(os.getenv('CALENDLY_CLIENT_ID'))}")
        print(f"Client Secret configured: {bool(os.getenv('CALENDLY_CLIENT_SECRET'))}")

        token_url = "https://auth.calendly.com/oauth/token"
        redirect_uri = f"{getattr(settings, 'FRONTEND_URL', 'http://localhost:5173')}/calendly/callback"

        token_data = {
            "client_id": os.getenv("CALENDLY_CLIENT_ID"),
            "client_secret": os.getenv("CALENDLY_CLIENT_SECRET"),
            "code": serializer.validated_data["code"],
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri,
        }

        code_verifier = serializer.validated_data.get("code_verifier")
        if code_verifier:
            token_data["code_verifier"] = code_verifier

        print(f"Using redirect_uri: {redirect_uri}")

        try:
            response = requests.post(token_url, data=token_data, timeout=30)

            print(f"Response status: {response.status_code}")
            print(f"Response headers: {dict(response.headers)}")
            print(f"Response body: {response.text}")

            if response.status_code == 400:
                try:
                    error_data = response.json()
                    error_msg = error_data.get(
                        "error_description", error_data.get("error", "Unknown error")
                    )

                    if "code_verifier" in error_msg.lower():
                        return Response(
                            {
                                "error": "Calendly OAuth error: Missing code_verifier",
                                "message": "This OAuth flow requires PKCE. You must provide the code_verifier that was generated when starting the OAuth flow.",
                                "debug_info": {
                                    "status_code": response.status_code,
                                    "response_body": response.text,
                                    "redirect_uri_used": redirect_uri,
                                    "solution": "Add 'code_verifier' field to your request body with the value that was generated on the frontend.",
                                },
                            },
                            status=status.HTTP_400_BAD_REQUEST,
                        )

                    return Response(
                        {
                            "error": f"Calendly OAuth error: {error_msg}",
                            "debug_info": {
                                "status_code": response.status_code,
                                "response_body": response.text,
                                "redirect_uri_used": redirect_uri,
                            },
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                except ValueError:
                    return Response(
                        {
                            "error": "Invalid response from Calendly OAuth",
                            "debug_info": {
                                "status_code": response.status_code,
                                "response_body": response.text,
                            },
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            response.raise_for_status()
            token_info = response.json()

            user_response = requests.get(
                "https://api.calendly.com/users/me",
                headers={"Authorization": f"Bearer {token_info['access_token']}"},
                timeout=30,
            )
            user_response.raise_for_status()
            user_info = user_response.json()

            organization, error_response = get_organization_from_request(request)
            if error_response:
                return error_response

            try:
                integration, created = Integration.objects.update_or_create(
                    organization=organization,
                    provider=Provider_Choices.CALENDLY,
                    defaults={
                        "access_token": token_info["access_token"],
                        "refresh_token": token_info.get("refresh_token"),
                        "expires_at": timezone.now()
                        + timedelta(seconds=token_info["expires_in"]),
                        "config_blob": {
                            "user_uri": user_info["resource"]["uri"],
                            "user_name": user_info["resource"]["name"],
                            "scheduling_url": user_info["resource"]["scheduling_url"],
                        },
                        "is_active": True,
                    },
                )
            except Exception as e:
                return Response(
                    {
                        "error": "Failed to save integration",
                        "details": str(e),
                        "suggestion": "Check your ENCRYPTION_KEY setting",
                    },
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            return Response(
                {
                    "message": "Successfully connected to Calendly",
                    "integration": IntegrationSerializer(integration).data,
                }
            )

        except requests.exceptions.Timeout:
            return Response(
                {"error": "Request to Calendly timed out"},
                status=status.HTTP_408_REQUEST_TIMEOUT,
            )
        except requests.exceptions.RequestException as e:
            return Response(
                {"error": "Failed to connect to Calendly", "debug_info": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get"])
    def events(self, request):
        IntegrationUtilService.log_user_info(request)

        organization, error_response = get_organization_from_request(request)
        if error_response:
            return error_response

        try:
            integration = Integration.objects.get(
                organization=organization,
                provider=Provider_Choices.CALENDLY,
                is_active=True,
            )

            params, start_date, end_date = CalendlyService.get_events_params(request, integration)

            headers = {
                "Authorization": f"Bearer {integration.get_access_token()}",
                "Content-Type": "application/json",
            }

            response = requests.get(
                "https://api.calendly.com/scheduled_events",
                params=params,
                headers=headers,
            )
            response.raise_for_status()

            events_data = response.json()["collection"]
            dates_list = CalendlyService.organize_events_by_date(events_data, start_date, end_date)

            return Response(
                {
                    "events_by_date": dates_list,
                    "metadata": {
                        "total_events": len(events_data),
                        "date_range": {
                            "start_date": start_date.date().isoformat(),
                            "end_date": end_date.date().isoformat(),
                        },
                        "connected_user": {
                            "name": integration.config_blob.get("user_name"),
                            "uri": integration.config_blob.get("user_uri"),
                            "scheduling_url": integration.config_blob.get(
                                "scheduling_url"
                            ),
                        },
                    },
                }
            )

        except Integration.DoesNotExist:
            return Response(
                {"error": "Calendly integration not found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        except requests.exceptions.HTTPError as e:
            return CalendlyService.handle_http_error(e, integration)
        except requests.exceptions.RequestException:
            return Response(
                {"error": "Failed to fetch Calendly events"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get"])
    def users(self, request):
        try:
            organization, error_response = get_organization_from_request(request)
            if error_response:
                return error_response

            integration = Integration.objects.get(
                organization=organization,
                provider=Provider_Choices.CALENDLY,
                is_active=True,
            )

            headers = {
                "Authorization": f"Bearer {integration.get_access_token()}",
                "Content-Type": "application/json",
            }

            user_response = requests.get(
                "https://api.calendly.com/users/me", headers=headers
            )
            user_response.raise_for_status()
            user_data = user_response.json()

            return Response(
                {
                    "user": user_data.get("resource", {}),
                    "connected_at": integration.connected_at,
                    "is_active": integration.is_active,
                }
            )

        except Integration.DoesNotExist:
            return Response(
                {"error": "Calendly integration not found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        except requests.exceptions.HTTPError as e:
            if e.response.status_code == 401:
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
                    {"error": f"Failed to fetch Calendly user: {str(e)}"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        except requests.exceptions.RequestException as e:
            return Response(
                {"error": f"Failed to fetch Calendly user: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get"])
    def connection_status(self, request):
        try:
            organization, error_response = get_organization_from_request(request)
            if error_response:
                return error_response

            integration = Integration.objects.get(
                organization=organization,
                provider=Provider_Choices.CALENDLY,
                is_active=True,
            )

            return Response(
                {
                    "is_connected": True,
                    "scheduling_url": integration.config_blob.get("scheduling_url"),
                    "user_name": integration.config_blob.get("user_name"),
                }
            )

        except Integration.DoesNotExist:
            return Response(
                {"is_connected": False, "scheduling_url": None, "user_name": None}
            )

    @action(detail=False, methods=["get"])
    def availability(self, request):
        try:
            organization, error_response = get_organization_from_request(request)
            if error_response:
                return error_response

            integration = Integration.objects.get(
                organization=organization,
                provider=Provider_Choices.CALENDLY,
                is_active=True,
            )

            schedules_url = "https://api.calendly.com/user_availability_schedules"
            headers = {
                "Authorization": f"Bearer {integration.get_access_token()}",
                "Content-Type": "application/json",
            }

            params = {"user": integration.config_blob["user_uri"]}

            response = requests.get(schedules_url, headers=headers, params=params)
            response.raise_for_status()

            availability_data = response.json()

            schedules = []
            for schedule in availability_data.get("collection", []):
                schedule_details_url = f"https://api.calendly.com/user_availability_schedules/{schedule['uri'].split('/')[-1]}"
                schedule_response = requests.get(schedule_details_url, headers=headers)
                schedule_response.raise_for_status()
                schedules.append(schedule_response.json()["resource"])

            return Response({"schedules": schedules})

        except Integration.DoesNotExist:
            return Response(
                {"error": "Calendly integration not found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        except requests.exceptions.RequestException as e:
            return Response(
                {"error": f"Failed to fetch Calendly availability: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get"])
    def meetings(self, request):
        organization, error_response = get_organization_from_request(request)
        if error_response:
            return error_response
        try:
            integration = Integration.objects.get(
                organization=organization,
                provider=Provider_Choices.CALENDLY,
                is_active=True,
            )
            meetings_url = "https://api.calendly.com/scheduled_events"
            headers = {
                "Authorization": f"Bearer {integration.get_access_token()}",
                "Content-Type": "application/json",
            }
            start_date = (timezone.now() - timedelta(days=30)).isoformat()
            end_date = (timezone.now() + timedelta(days=60)).isoformat()
            params = {
                "user": integration.config_blob["user_uri"],
                "min_start_time": start_date,
                "max_start_time": end_date,
                "status": "active",
            }
            response = requests.get(meetings_url, headers=headers, params=params)
            response.raise_for_status()
            meetings_data = response.json()
            meetings = []
            for meeting in meetings_data.get("collection", []):
                invitees_url = f"https://api.calendly.com/scheduled_events/{meeting['uri'].split('/')[-1]}/invitees"
                invitees_response = requests.get(invitees_url, headers=headers)
                invitees_response.raise_for_status()
                meeting["invitees"] = invitees_response.json().get("collection", [])
                meetings.append(meeting)
            return Response(
                {
                    "meetings": meetings,
                    "total_count": len(meetings),
                    "date_range": {"start_date": start_date, "end_date": end_date},
                }
            )
        except Integration.DoesNotExist:
            return Response(
                {"error": "Calendly integration not found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        except requests.exceptions.RequestException as e:
            return Response(
                {"error": f"Failed to fetch Calendly meetings: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["post"])
    def cancel_meeting(self, request):
        try:
            serializer = CalendlyCancelRescheduleSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)

            meeting_uri = serializer.validated_data["meeting_uri"]
            reason = serializer.validated_data["reason"]
            new_start_time = serializer.validated_data.get("new_start_time")
            new_end_time = serializer.validated_data.get("new_end_time")
            reschedule = serializer.validated_data.get("reschedule", False)

            organization, error_response = get_organization_from_request(request)
            if error_response:
                return error_response

            integration = Integration.objects.get(
                organization=organization,
                provider=Provider_Choices.CALENDLY,
                is_active=True,
            )

            headers = {
                "Authorization": f"Bearer {integration.get_access_token()}",
                "Content-Type": "application/json",
            }

            meeting_response = requests.get(meeting_uri, headers=headers)
            meeting_response.raise_for_status()
            meeting_resource = meeting_response.json().get("resource", {})

            user_response = requests.get(
                "https://api.calendly.com/users/me", headers=headers
            )
            user_response.raise_for_status()
            current_user_uri = user_response.json().get("resource", {}).get("uri")

            permission_error = CalendlyService.validate_cancellation_permissions(
                meeting_resource, current_user_uri
            )
            if permission_error:
                return permission_error

            cancel_response = requests.post(
                f"{meeting_uri}/cancellation", headers=headers, json={"reason": reason}
            )
            cancel_response.raise_for_status()

            response_data = {
                "message": "Meeting cancelled successfully",
                "cancelled_meeting_uri": meeting_uri,
                "cancelled_meeting_details": {
                    "name": meeting_resource.get("name"),
                    "start_time": meeting_resource.get("start_time"),
                    "end_time": meeting_resource.get("end_time"),
                    "event_type": meeting_resource.get("event_type"),
                },
            }

            if reschedule and new_start_time and new_end_time:
                reschedule_data = CalendlyService.handle_reschedule_request(
                    meeting_resource, headers, new_start_time, new_end_time
                )
                response_data.update(reschedule_data)

            return Response(response_data)

        except Integration.DoesNotExist:
            return Response(
                {"error": "Calendly integration not found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        except requests.exceptions.HTTPError as e:
            return CalendlyService.handle_cancellation_error(e)
        except requests.exceptions.RequestException as e:
            return Response(
                {"error": f"Failed to cancel meeting: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["get", "post"])
    def event_types(self, request):
        if request.method == "GET":
            return self._get_event_types(request)
        elif request.method == "POST":
            return self._create_event_type(request)

    def _get_event_types(self, request) -> Response:
        try:
            organization, error_response = get_organization_from_request(request)
            if error_response:
                return error_response

            integration = Integration.objects.get(
                organization=organization,
                provider=Provider_Choices.CALENDLY,
                is_active=True,
            )

            headers = {
                "Authorization": f"Bearer {integration.get_access_token()}",
                "Content-Type": "application/json",
            }

            event_types_url = "https://api.calendly.com/event_types"
            params = {"user": integration.config_blob["user_uri"], "active": "true"}

            response = requests.get(event_types_url, headers=headers, params=params)
            response.raise_for_status()

            event_types_data = response.json()

            event_types = []
            for event_type in event_types_data.get("collection", []):
                event_types.append(
                    {
                        "uri": event_type["uri"],
                        "name": event_type["name"],
                        "description": event_type.get("description"),
                        "duration": event_type["duration"],
                        "kind": event_type["kind"],
                        "slug": event_type["slug"],
                        "color": event_type["color"],
                        "active": event_type["active"],
                        "scheduling_url": event_type["scheduling_url"],
                        "internal_note": event_type.get("internal_note"),
                        "profile": event_type.get("profile", {}),
                    }
                )

            return Response(
                {
                    "event_types": event_types,
                    "total_count": len(event_types),
                    "connected_user": {
                        "name": integration.config_blob.get("user_name"),
                        "uri": integration.config_blob.get("user_uri"),
                        "scheduling_url": integration.config_blob.get("scheduling_url"),
                    },
                }
            )

        except Integration.DoesNotExist:
            return Response(
                {"error": "Calendly integration not found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        except requests.exceptions.RequestException as e:
            return Response(
                {"error": f"Failed to fetch event types: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    def _create_event_type(self, request) -> Response:
        try:
            serializer = CalendlyCreateEventTypeSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            validated_data = serializer.validated_data

            organization, error_response = get_organization_from_request(request)
            if error_response:
                return error_response

            integration = Integration.objects.get(
                organization=organization,
                provider=Provider_Choices.CALENDLY,
                is_active=True,
            )

            headers = {
                "Authorization": f"Bearer {integration.get_access_token()}",
                "Content-Type": "application/json",
            }

            return CalendlyService.create_one_off_event_type(validated_data, headers, integration)

        except Integration.DoesNotExist:
            return Response(
                {"error": "Calendly integration not connected"},
                status=status.HTTP_403_FORBIDDEN,
            )
        except requests.exceptions.HTTPError as e:
            error_detail = ""
            if hasattr(e, "response") and e.response.text:
                try:
                    error_detail = e.response.json()
                except (ValueError, TypeError):
                    error_detail = e.response.text

            return Response(
                {"error": f"Calendly API error: {str(e)}", "details": error_detail},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except requests.exceptions.RequestException as e:
            return Response(
                {"error": f"Failed to create one-off event type: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        except Exception as e:
            return Response(
                {"error": f"Unexpected error: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["get"])
    def event_types_info(self, request):
        return Response(
            {
                "message": "Calendly API v2 Limitations for Event Type Creation",
                "limitations": {
                    "regular_event_types": "Cannot be created via API - must be created manually in Calendly",
                    "one_off_event_types": "Can be created via API with date range limitations",
                    "supported_operations": [
                        "List existing event types (GET)",
                        "Create one-off event types (POST)",
                        "Get availability for event types",
                    ],
                },
                "one_off_event_type_info": {
                    "description": "Temporary event types with specific date ranges",
                    "max_duration": "365 days",
                    "use_cases": [
                        "Special events",
                        "Limited-time offerings",
                        "Temporary scheduling needs",
                    ],
                },
                "alternatives": {
                    "regular_event_types": "Create manually in Calendly dashboard",
                    "embed_calendly": "Use Calendly embed widgets for booking",
                    "scheduling_links": "Generate single-use scheduling links",
                },
                "api_endpoints": {
                    "create_one_off": "POST /api/v1/integrations/calendly/event_types/",
                    "list_event_types": "GET /api/v1/integrations/calendly/event_types/",
                    "get_availability": "POST /api/v1/integrations/calendly/available_times/",
                },
            }
        )

    @action(detail=False, methods=["post"])
    def available_times(self, request):
        try:
            serializer = CalendlyAvailableTimesSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)

            event_type_uri = serializer.validated_data["event_type_uri"]
            start_time = serializer.validated_data["start_time"]
            end_time = serializer.validated_data["end_time"]

            validation_error = CalendlyAvailabilityService.validate_available_times_input(start_time, end_time)
            if validation_error:
                return validation_error

            integration, setup_error, headers = CalendlyAvailabilityService.setup_available_times_integration(request)
            if setup_error:
                return setup_error

            event_type_response = requests.get(event_type_uri, headers=headers)
            event_type_response.raise_for_status()
            event_type_data = event_type_response.json()["resource"]

            available_times_data = CalendlyAvailabilityService.fetch_calendly_available_times(
                event_type_uri, start_time, end_time, headers
            )

            all_slots, available_slots_set = CalendlyAvailabilityService.process_available_slots(
                available_times_data, event_type_data
            )

            response_data = CalendlyAvailabilityService.process_available_times_response(
                all_slots,
                start_time,
                end_time,
                available_slots_set,
                event_type_data,
                event_type_uri,
                integration,
                type(
                    "Response",
                    (),
                    {"status_code": 200, "json": lambda: available_times_data},
                )(),
            )

            return Response(response_data)

        except requests.exceptions.HTTPError as e:
            return CalendlyAvailabilityService.handle_available_times_error(e)
        except requests.exceptions.RequestException as e:
            return Response(
                {"error": f"Failed to get available times: {str(e)}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

    @action(detail=False, methods=["post"])
    def disconnect(self, request):
        try:
            organization, error_response = get_organization_from_request(request)
            if error_response:
                return error_response

            try:
                integration = Integration.objects.get(
                    organization=organization,
                    provider=Provider_Choices.CALENDLY,
                    is_active=True,
                )
            except Integration.DoesNotExist:
                return Response(
                    {
                        "message": "Calendly integration is not connected for this organization",
                        "organization_id": organization.id,
                        "organization_name": f"{organization.first_name} {organization.last_name}",
                        "was_connected": False
                    },
                    status=status.HTTP_200_OK,
                )

            user_name = integration.config_blob.get("user_name", "Unknown User")
            scheduling_url = integration.config_blob.get("scheduling_url", "")
            connected_at = integration.connected_at

            integration.is_active = False
            integration.save()

            return Response(
                {
                    "message": "Calendly integration disconnected successfully",
                    "organization_id": organization.id,
                    "organization_name": f"{organization.first_name} {organization.last_name}",
                    "was_connected": True,
                    "disconnected_user": user_name,
                    "scheduling_url": scheduling_url,
                    "originally_connected_at": connected_at,
                }
            )

        except Exception as e:
            logger.error(f"Error disconnecting Calendly integration: {str(e)}")
            return Response(
                {"error": f"Failed to disconnect Calendly integration: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            ) 