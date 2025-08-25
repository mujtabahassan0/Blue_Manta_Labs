from django.contrib.auth.backends import BaseBackend
from django.db.models import Q
from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken

from .models import PlatformAdmins, Organization


class CustomJWTAuthentication(JWTAuthentication):
    user_id_claim = 'user_id'
    
    def get_user(self, validated_token):
        try:
            user_id = validated_token[self.user_id_claim]
            user_type = validated_token.get('type', 'platform_admin')
            
            if user_type == 'organization':
                try:
                    user = Organization.objects.get(id=user_id)
                    if not user.is_active:
                        raise InvalidToken('Your organization account has been deactivated. Please contact your administrator to reactivate your account.')
                    return user
                except Organization.DoesNotExist:
                    raise InvalidToken('No organization matching this token was found')
            else:
                try:
                    user = PlatformAdmins.objects.get(id=user_id)
                    if not user.is_active:
                        raise InvalidToken('Your account has been deactivated. Please contact support.')
                    return user
                except PlatformAdmins.DoesNotExist:
                    raise InvalidToken('No user matching this token was found')
                    
        except KeyError:
            raise InvalidToken('Token contained no recognizable user identification')


class PlatformAdminAuthBackend(BaseBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username or not password:
            return None

        try:
            user = PlatformAdmins.objects.get(
                Q(email=username) | Q(username=username)
            )
            if user.check_password(password):
                if not user.is_active:
                    return None
                return user
        except PlatformAdmins.DoesNotExist:
            return None

        return None

    def get_user(self, user_id):
        try:
            return PlatformAdmins.objects.get(pk=user_id)
        except PlatformAdmins.DoesNotExist:
            return None


class OrganizationTokenBackend(BaseBackend):
    def authenticate(self, request, email=None, password=None):
        if not email or not password:
            return None

        try:
            user = Organization.objects.get(contact_email=email)
            if user.check_password(password):
                if not user.is_active:
                    return None
                return user
        except Organization.DoesNotExist:
            return None

    def get_user(self, user_id):
        try:
            return Organization.objects.get(pk=user_id)
        except Organization.DoesNotExist:
            return None 