from rest_framework import permissions, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.models.organization_models import Organization

from ..models.outbound_event import OutboundEvent
from ..serializers.outbound_event import OutboundEventSerializer


class OutboundEventViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = OutboundEventSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        queryset = OutboundEvent.objects.all().order_by("-created_at")
        status_param = self.request.query_params.get("status")
        if status_param:
            queryset = queryset.filter(status=status_param)
        if isinstance(self.request.user, Organization):
            queryset = queryset.filter(organization=self.request.user)
        return queryset

    @action(detail=True, methods=["post"], url_path="retry")
    def retry(self, request, pk=None):
        try:
            event = self.get_object()
            if event.status != OutboundEvent.STATUS_FAILED:
                return Response(
                    {"error": "Only failed events can be retried."}, status=400
                )
            event.status = OutboundEvent.STATUS_PENDING
            event.last_error = None
            event.response_code = None
            event.response_body = None
            event.next_retry_at = None
            event.save()
            return Response({"message": "Event reset to pending."})
        except Exception as e:
            return Response({"error": str(e)}, status=500) 