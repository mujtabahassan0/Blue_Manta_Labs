from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from .models import Lead
from .serializers import LeadSerializer
from apps.accounts.permissions import IsOrganizationAuthenticated, IsPlatformAdmin
from apps.accounts.models.organization_models import Organization
import logging

logger = logging.getLogger(__name__)


class LeadViewSet(viewsets.ModelViewSet):
    queryset = Lead.objects.all()
    serializer_class = LeadSerializer
    permission_classes = [IsOrganizationAuthenticated]

    def get_queryset(self):
        if hasattr(self.request, 'user') and hasattr(self.request.user, 'id') and not self.request.user.is_anonymous:
            return self.queryset.filter(organization=self.request.user)
        return self.queryset.none()

    def list(self, request, *args, **kwargs):
        queryset = self.filter_queryset(self.get_queryset())
        serializer = self.get_serializer(queryset, many=True)
        return Response({
            'leads': serializer.data,
            'total_count': queryset.count()
        })
    
    def destroy(self, request, *args, **kwargs):
        try:
            lead = self.get_object()
            lead.delete()
            return Response({"message": "Lead deleted successfully"}, status=status.HTTP_204_NO_CONTENT)
        except Exception as e:
            logger.error(f"Error deleting lead: {str(e)}")
            return Response({"error": f"Error deleting lead: {str(e)}"}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    @action(detail=False, methods=['get'])
    def stats(self, request):
        queryset = self.get_queryset()
        
        stats = {
            'total_leads': queryset.count(),
            'new_leads': queryset.filter(status='new').count(),
            'contacted_leads': queryset.filter(status='contacted').count(),
            'qualified_leads': queryset.filter(status='qualified').count(),
            'converted_leads': queryset.filter(status='converted').count(),
            'lost_leads': queryset.filter(status='lost').count(),
        }
        
        return Response(stats)

    @action(detail=False, methods=['get'], permission_classes=[IsPlatformAdmin])
    def organization_leads(self, request):
        try:
            organization_id = request.query_params.get('organization_id')
            
            if not organization_id:
                return Response({
                    'error': 'organization_id parameter is required'
                }, status=status.HTTP_400_BAD_REQUEST)
            
            try:
                organization = Organization.objects.get(id=organization_id)
            except Organization.DoesNotExist:
                return Response({
                    'error': 'Organization not found'
                }, status=status.HTTP_404_NOT_FOUND)
            
            queryset = Lead.objects.filter(organization=organization)
            serializer = self.get_serializer(queryset, many=True)
            
            return Response({
                'leads': serializer.data,
                'total_count': queryset.count(),
                'organization': {
                    'id': organization.id,
                    'name': f"{organization.first_name} {organization.last_name}",
                    'email': organization.contact_email
                }
            })
            
        except Exception as e:
            logger.error(f"Error getting organization leads: {str(e)}")
            return Response({
                'error': f'Error getting organization leads: {str(e)}'
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
