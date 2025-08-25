import logging
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from django.db import transaction
from django.core.cache import cache

from apps.chatbots.models.appointment import Appointment
from apps.chatbots.models.chatbot import Chatbot
from apps.chatbots.models.conversation import Conversation
from apps.chatbots.models.datasource import DataSource
from apps.chatbots.models.message import Message
from apps.chatbots.models.visitor import Visitor
from apps.integrations.models.integration import Integration
from apps.integrations.models.outbound_event import OutboundEvent
from apps.Leads.models import Lead

from apps.accounts.models.organization_models import Organization
from apps.accounts.models.admin_models import PlatformAdmins
from apps.accounts.permissions import IsOrganizationAuthenticated, IsPlatformAdmin
from apps.accounts.services import generate_otp, send_otp_email
from apps.accounts.serializers.organization_serializers import (
    OrganizationLoginSerializer,
    OrganizationSerializer,
    OrganizationCreateSerializer,
    OrganizationUpdateSerializer,
    OrganizationResetPasswordOTPSerializer,
    OrganizationResetPasswordSerializer,
)

logger = logging.getLogger(__name__)


class OrganizationViewSet(viewsets.ModelViewSet):
    
    serializer_class = OrganizationSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        if self.action == 'create':
            return Organization._default_manager.all()
        
        if isinstance(self.request.user, PlatformAdmins):
            return Organization._default_manager.all()
        elif hasattr(self.request.user, "created_business_owners"):
            return Organization._default_manager.filter(created_by=self.request.user)
        else:
            return Organization._default_manager.none()

    def get_serializer_class(self):
        if self.action == "login":
            return OrganizationLoginSerializer
        elif self.action == "create":
            return OrganizationCreateSerializer
        elif self.action in ["update", "partial_update"]:
            return OrganizationUpdateSerializer
        elif self.action == "send_reset_password_otp":
            return OrganizationResetPasswordOTPSerializer
        elif self.action == "reset_password":
            return OrganizationResetPasswordSerializer
        return self.serializer_class
    
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        organization = serializer.save()

        refresh = RefreshToken()
        refresh["type"] = "organization"
        refresh["user_id"] = organization.id
        refresh["organization_id"] = organization.id
        refresh["email"] = organization.contact_email

        return Response(
            {
                "message": "Organization created successfully.",
                "organization": OrganizationSerializer(organization).data,
                "tokens": {
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                },
            },
            status=status.HTTP_201_CREATED,
        )

    def update(self, request, *args, **kwargs):
        if not isinstance(request.user, PlatformAdmins):
            return Response(
                {"error": "Only platform admins can update organization details."},
                status=status.HTTP_403_FORBIDDEN,
            )

        partial = kwargs.pop("partial", False)
        instance = self.get_object()

        protected_fields = ["id", "created_by", "created_at"]
        for field in protected_fields:
            if field in request.data:
                request.data.pop(field)

        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)

        if "contact_email" in request.data:
            email = request.data["contact_email"]
            if (
                Organization.objects.filter(contact_email=email)
                .exclude(id=instance.id)
                .exists()
            ):
                return Response(
                    {"error": "An organization with this email already exists."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        serializer.save()

        return Response(
            {
                "message": "Organization updated successfully.",
                "organization": serializer.data,
            },
            status=status.HTTP_200_OK,
        )

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    @action(detail=True, methods=["post"], permission_classes=[IsPlatformAdmin])
    def deactivate(self, request, pk=None):
        try:
            organization = self.get_object()

            if not organization.is_active:
                return Response(
                    {"message": "Organization is already deactivated."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            organization.is_active = False
            organization.save()

            return Response(
                {
                    "message": "Organization deactivated successfully.",
                    "organization": OrganizationSerializer(organization).data,
                },
                status=status.HTTP_200_OK,
            )
        except Organization.DoesNotExist:
            return Response(
                {"error": "Organization not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

    @action(detail=True, methods=["post"], permission_classes=[IsPlatformAdmin])
    def activate(self, request, pk=None):
        try:
            organization = self.get_object()

            if organization.is_active:
                return Response(
                    {"message": "Organization is already active."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            organization.is_active = True
            organization.save()

            return Response(
                {
                    "message": "Organization activated successfully.",
                    "organization": OrganizationSerializer(organization).data,
                },
                status=status.HTTP_200_OK,
            )
        except Organization.DoesNotExist:
            return Response(
                {"error": "Organization not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        if not isinstance(request.user, PlatformAdmins):
            return Response(
                {"error": "Only platform admins can delete organizations."},
                status=status.HTTP_403_FORBIDDEN,
            )

        organization = self.get_object()

        try:
            # Get counts before deletion
            chatbots_count = Chatbot.objects.filter(organization=organization).count()
            visitors_count = Visitor.objects.filter(organization_id=organization).count()
            integrations_count = Integration.objects.filter(organization=organization).count()
            leads_count = Lead.objects.filter(organization=organization).count()
            outbound_events_count = OutboundEvent.objects.filter(organization=organization).count()

            conversations_count = 0
            messages_count = 0
            appointments_count = 0
            datasources_count = 0

            for chatbot in Chatbot.objects.filter(organization=organization):
                conversations_count += Conversation.objects.filter(chatbot_id=chatbot).count()
                appointments_count += Appointment.objects.filter(chatbot_id=chatbot).count()
                datasources_count += DataSource.objects.filter(chatbot_id=chatbot).count()
                for conversation in Conversation.objects.filter(chatbot_id=chatbot):
                    messages_count += Message.objects.filter(conversation_id=conversation).count()

            organization_data = {
                "id": organization.id,
                "name": f"{organization.first_name} {organization.last_name}",
                "contact_email": organization.contact_email,
            }

            # Delete related objects in the correct order to avoid circular references
            logger.info(f"Starting deletion of organization {organization.id} and related data")
            
            # 1. Delete messages first (deepest level)
            for chatbot in Chatbot.objects.filter(organization=organization):
                for conversation in Conversation.objects.filter(chatbot_id=chatbot):
                    Message.objects.filter(conversation_id=conversation).delete()
                    logger.debug(f"Deleted messages for conversation {conversation.id}")
                
                # 2. Delete conversations
                Conversation.objects.filter(chatbot_id=chatbot).delete()
                logger.debug(f"Deleted conversations for chatbot {chatbot.id}")
                
                # 3. Delete appointments and data sources
                Appointment.objects.filter(chatbot_id=chatbot).delete()
                DataSource.objects.filter(chatbot_id=chatbot).delete()
                logger.debug(f"Deleted appointments and data sources for chatbot {chatbot.id}")
            
            # 4. Delete leads
            Lead.objects.filter(organization=organization).delete()
            logger.debug(f"Deleted {leads_count} leads")
            
            # 5. Delete outbound events
            OutboundEvent.objects.filter(organization=organization).delete()
            logger.debug(f"Deleted {outbound_events_count} outbound events")
            
            # 6. Delete integrations
            Integration.objects.filter(organization=organization).delete()
            logger.debug(f"Deleted {integrations_count} integrations")
            
            # 7. Delete visitors
            Visitor.objects.filter(organization_id=organization).delete()
            logger.debug(f"Deleted {visitors_count} visitors")
            
            # 8. Delete chatbots
            Chatbot.objects.filter(organization=organization).delete()
            logger.debug(f"Deleted {chatbots_count} chatbots")
            
            # 9. Finally delete the organization
            organization.delete()
            logger.info(f"Successfully deleted organization {organization_data['id']}")
            
            logger.info(f"Organization deletion completed - Total items deleted: "
                       f"chatbots={chatbots_count}, visitors={visitors_count}, "
                       f"conversations={conversations_count}, messages={messages_count}, "
                       f"appointments={appointments_count}, data_sources={datasources_count}, "
                       f"integrations={integrations_count}, leads={leads_count}, "
                       f"outbound_events={outbound_events_count}")

            return Response(
                {
                    "message": "Organization and all related data deleted successfully.",
                    "deleted_organization": organization_data,
                    "deleted_counts": {
                        "chatbots": chatbots_count,
                        "visitors": visitors_count,
                        "conversations": conversations_count,
                        "messages": messages_count,
                        "appointments": appointments_count,
                        "data_sources": datasources_count,
                        "integrations": integrations_count,
                        "leads": leads_count,
                        "outbound_events": outbound_events_count,
                    },
                },
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.error(f"Failed to delete organization {organization.id}: {str(e)}")
            import traceback
            logger.error(f"Full traceback: {traceback.format_exc()}")
            return Response(
                {"error": f"Failed to delete organization: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["post"])
    def login(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        organization = serializer.validated_data["organization"]

        if not organization.is_active:
            return Response(
                {
                    "error": "Your organization account has been deactivated. Please contact your administrator to reactivate your account."
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        refresh = RefreshToken()
        refresh["type"] = "organization"
        refresh["user_id"] = organization.id
        refresh["organization_id"] = organization.id
        refresh["email"] = organization.contact_email

        return Response(
            {
                "message": "Organization logged in successfully.",
                "organization": OrganizationSerializer(organization).data,
                "tokens": {
                    "refresh": str(refresh),
                    "access": str(refresh.access_token),
                },
            },
            status=status.HTTP_200_OK,
        )

    @action(
        detail=False,
        methods=["get"],
        url_path="get_organizations",
        permission_classes=[IsPlatformAdmin],
    )
    def get_organizations(self, request):
        organizations = Organization.objects.all()
        
        page_size = int(request.query_params.get('page_size', 10))
        page = int(request.query_params.get('page', 1))
        start = (page - 1) * page_size
        end = start + page_size
        total_count = organizations.count()
        paginated_organizations = organizations[start:end]
        
        serializer = self.get_serializer(paginated_organizations, many=True)
        return Response({
            "organizations": serializer.data,
            "total_count": total_count,
            "page": page,
            "page_size": page_size,
            "total_pages": (total_count + page_size - 1)//page_size
        }, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"], permission_classes=[IsOrganizationAuthenticated])
    def organization_details(self, request):
        if not isinstance(request.user, Organization):
            return Response(
                {"error": "Only organizations can access their details."},
                status=status.HTTP_403_FORBIDDEN,
            )

        organization = request.user
        
        organization_data = {
            "first_name": organization.first_name,
            "last_name": organization.last_name,
            "phone_number": organization.phone_number,
            "contact_email": organization.contact_email,
            "logo": organization.logo.url if organization.logo else None,
        }

        return Response(
            {
                "message": "Organization details retrieved successfully.",
                "organization": organization_data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["patch"], permission_classes=[IsOrganizationAuthenticated])
    def update_organization_details(self, request):
        if not isinstance(request.user, Organization):
            return Response(
                {"error": "Only organizations can update their details."},
                status=status.HTTP_403_FORBIDDEN,
            )

        organization = request.user

        allowed_fields = ["first_name", "last_name", "phone_number", "contact_email","logo"]
        update_data = {}
        
        for field in allowed_fields:
            if field in request.data:
                update_data[field] = request.data[field]

        if not update_data:
            return Response(
                {"error": "No valid fields provided for update. Allowed fields: first_name, last_name, phone_number, contact_email, logo"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if "contact_email" in update_data:
            email = update_data["contact_email"]
            if (
                Organization.objects.filter(contact_email=email)
                .exclude(id=organization.id)
                .exists()
            ):
                return Response(
                    {"error": "An organization with this email already exists."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        try:
            for field, value in update_data.items():
                setattr(organization, field, value)
            
            organization.save(update_fields=list(update_data.keys()))

            updated_data = {
                "first_name": organization.first_name,
                "last_name": organization.last_name,
                "phone_number": organization.phone_number,
                "contact_email": organization.contact_email,
                "logo": organization.logo.url if organization.logo else None,
            }

            return Response(
                {
                    "message": "Organization details updated successfully.",
                    "organization": updated_data,
                },
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            return Response(
                {"error": f"Failed to update organization details: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["get"], url_path="organization_stats", permission_classes=[IsPlatformAdmin])
    def organization_stats(self, request):
        from django.utils import timezone
        from django.db.models import Count

        now = timezone.now()
        start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        total_organizations = Organization.objects.count()
        active_organizations = Organization.objects.filter(is_active=True).count()
        inactive_organizations = Organization.objects.filter(is_active=False).count()
        created_this_month = Organization.objects.filter(created_at__gte=start_of_month).count()

        return Response(
            {
                "total_organizations": total_organizations,
                "active_organizations": active_organizations,
                "inactive_organizations": inactive_organizations,
                "created_this_month": created_this_month,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["post"], permission_classes=[IsOrganizationAuthenticated])
    def send_otp(self, request):
        if not isinstance(request.user, Organization):
            logger.warning(f"Unauthorized OTP request attempt - User type: {type(request.user)}")
            return Response(
                {"error": "Only organizations can request password reset OTP."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = OrganizationResetPasswordOTPSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        organization = request.user
        
        logger.info(f"OTP request initiated for organization ID: {organization.id}, Email: {organization.contact_email}")
        
        otp = generate_otp()
        logger.info(f"OTP generated for organization {organization.id}: {otp[:2]}****")
        
        cache_key = f"password_reset_otp_{organization.id}"
        logger.info(f"Attempting to store OTP in cache with key: {cache_key}")
        
        try:
            cache.set(cache_key, otp, 300) 
            logger.info(f"✅ OTP stored in cache with key: {cache_key}, timeout: 300 seconds")
            
            stored_otp = cache.get(cache_key)
            if stored_otp:
                logger.info(f"✅ OTP verified in cache: {stored_otp[:2]}****")
            else:
                logger.error(f"❌ OTP not found in cache immediately after storing")
        except Exception as e:
            logger.error(f"❌ Failed to store OTP in cache: {str(e)}")
            return Response(
                {"error": "Failed to store OTP. Please try again."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        
        logger.info(f"Starting email sending process...")
        organization_name = f"{organization.first_name} {organization.last_name}"
        email_sent = send_otp_email(organization.contact_email, otp, organization_name)
        
        if not email_sent:
            logger.error(f"OTP email sending failed for organization {organization.id}")
            return Response(
                {"error": "Failed to send OTP email. Please try again."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        logger.info(f"OTP email sent successfully for organization {organization.id}")
        return Response(
            {
                "message": "OTP sent successfully to your email address.",
                "email": organization.contact_email,
                "expires_in": "5 minutes",
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["post"], permission_classes=[IsOrganizationAuthenticated])
    def reset_password(self, request):
        if not isinstance(request.user, Organization):
            logger.warning(f"Unauthorized password reset attempt - User type: {type(request.user)}")
            return Response(
                {"error": "Only organizations can reset their password."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = OrganizationResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        organization = request.user
        otp = serializer.validated_data["otp"]
        new_password = serializer.validated_data["new_password"]

        logger.info(f"Password reset attempt for organization ID: {organization.id}, Email: {organization.contact_email}")
        logger.info(f"OTP provided: {otp[:2]}****")

        cache_key = f"password_reset_otp_{organization.id}"
        cached_otp = cache.get(cache_key)
        
        logger.info(f"Checking OTP from cache with key: {cache_key}")
        logger.info(f"Cached OTP found: {'Yes' if cached_otp else 'No'}")

        if not cached_otp:
            logger.warning(f"OTP expired or not found for organization {organization.id}")
            logger.warning(f"Cache key: {cache_key}")
            logger.warning(f"Time elapsed since OTP generation: ~47 seconds")
            return Response(
                {"error": "OTP has expired or is invalid. Please request a new OTP."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if cached_otp != otp:
            logger.warning(f"Invalid OTP provided for organization {organization.id}. Expected: {cached_otp[:2]}****, Got: {otp[:2]}****")
            return Response(
                {"error": "Invalid OTP. Please check and try again."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            organization.set_password(new_password)
            organization.save(update_fields=['password'])

            cache.delete(cache_key)

            logger.info(f"✅ Password reset successful for organization {organization.id}")

            return Response(
                {
                    "message": "Password reset successfully.",
                    "organization_id": organization.id,
                },
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            logger.error(f"❌ Password reset failed for organization {organization.id}: {str(e)}")
            return Response(
                {"error": f"Failed to reset password: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            ) 