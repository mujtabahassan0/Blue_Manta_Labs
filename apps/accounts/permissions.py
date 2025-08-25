from rest_framework import permissions


class IsOrganizationAuthenticated(permissions.BasePermission):

    def has_permission(self, request, view):    
        from apps.accounts.models.organization_models import Organization
        return bool(request.user and isinstance(request.user, Organization))


class IsPlatformAdmin(permissions.BasePermission):

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        from apps.accounts.models.admin_models import PlatformAdmins
        return isinstance(request.user, PlatformAdmins)


class IsOrganizationOrPlatformAdmin(permissions.BasePermission):

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        
        from apps.accounts.models.organization_models import Organization
        from apps.accounts.models.admin_models import PlatformAdmins
        return isinstance(request.user, (Organization, PlatformAdmins))
    
    def has_object_permission(self, request, view, obj):
        from apps.accounts.models.admin_models import PlatformAdmins
        if isinstance(request.user, PlatformAdmins):
            return True
        
        from apps.accounts.models.organization_models import Organization
        if isinstance(request.user, Organization):
            if hasattr(obj, 'chatbot_id'):
                return obj.chatbot_id.organization == request.user
            elif hasattr(obj, 'organization'):
                return obj.organization == request.user
        
        return False
