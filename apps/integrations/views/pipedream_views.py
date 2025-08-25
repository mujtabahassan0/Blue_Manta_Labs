from rest_framework import permissions, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models.organization_models import Organization
from apps.accounts.models.admin_models import PlatformAdmins

from ..models.integration import Integration
from ..models.choices import Provider_Choices
from ..serializers.integration import IntegrationSerializer


class PipedreamIntegrationViewSet(viewsets.ModelViewSet):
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
                    organization=organization, provider=Provider_Choices.PIPEDREAM
                )
            except Organization.DoesNotExist:
                return Integration.objects.none()
        elif isinstance(self.request.user, Organization):
            return Integration.objects.filter(
                organization=self.request.user, provider=Provider_Choices.PIPEDREAM
            )
        else:
            return Integration.objects.none()

    def perform_create(self, serializer):
        user = self.request.user
        if isinstance(user, PlatformAdmins):
            org_id = self.request.query_params.get("organization_id")
            if not org_id:
                raise serializers.ValidationError(
                    {
                        "organization": "organization_id query param required for PlatformAdmins"
                    }
                )
            from apps.accounts.models.organization_models import Organization

            try:
                organization = Organization.objects.get(id=org_id)
            except Organization.DoesNotExist:
                raise serializers.ValidationError(
                    {"organization": "Organization not found"}
                )
        elif hasattr(user, "id"):
            organization = user
        else:
            raise serializers.ValidationError(
                {"organization": "Could not determine organization from user"}
            )
        serializer.save(organization=organization, provider=Provider_Choices.PIPEDREAM)

    def perform_update(self, serializer):
        user = self.request.user
        if isinstance(user, PlatformAdmins):
            org_id = self.request.query_params.get("organization_id")
            if not org_id:
                raise serializers.ValidationError(
                    {
                        "organization": "organization_id query param required for PlatformAdmins"
                    }
                )
            from apps.accounts.models.organization_models import Organization

            try:
                organization = Organization.objects.get(id=org_id)
            except Organization.DoesNotExist:
                raise serializers.ValidationError(
                    {"organization": "Organization not found"}
                )
        elif hasattr(user, "id"):
            organization = user
        else:
            raise serializers.ValidationError(
                {"organization": "Could not determine organization from user"}
            )
        serializer.save(organization=organization, provider=Provider_Choices.PIPEDREAM)

    @action(detail=False, methods=["post"], url_path="test")
    def test_webhook(self, request):
        from apps.accounts.models.organization_models import Organization
        from apps.integrations.emitters import emit_lead_created
        from apps.Leads.models import Lead

        if not isinstance(request.user, Organization):
            return Response(
                {"error": "Only organization users can test webhooks."}, status=403
            )
        org = request.user
        dummy_lead = Lead(
            id=0,
            name="Test Lead",
            email="test@example.com",
            phone="1234567890",
            status="new",
            organization=org,
        )
        from apps.chatbots.models.chatbot import Chatbot

        dummy_chatbot = Chatbot(id=0, name="Test Chatbot", organization=org)
        try:
            emit_lead_created(dummy_lead, dummy_chatbot, org)
            return Response({"message": "Dummy lead.created event enqueued."})
        except Exception as e:
            return Response({"error": str(e)}, status=500) 