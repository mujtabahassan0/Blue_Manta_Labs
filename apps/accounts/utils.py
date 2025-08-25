from typing import Optional, Tuple
from rest_framework.response import Response
from .models import Organization, PlatformAdmins


def get_organization_from_request(request) -> Tuple[Optional[Organization], Optional[Response]]:

    if isinstance(request.user, PlatformAdmins):
        org_id = request.query_params.get('organization_id')
        if not org_id:
            return None, Response(
                {'error': 'organization_id is required for platform admin'}, 
                status=400
            )
        try:
            organization = Organization.objects.get(id=org_id)
            return organization, None
        except Organization.DoesNotExist:
            return None, Response(
                {'error': 'Organization not found'}, 
                status=404
            )
    elif isinstance(request.user, Organization):
        # Prevent Organization users from specifying organization_id
        if request.query_params.get('organization_id'):
            return None, Response(
                {'error': 'Organization users cannot specify organization_id'}, 
                status=403
            )
        return request.user, None
    else:
        return None, Response(
            {'error': 'Invalid user type'}, 
            status=403
        ) 