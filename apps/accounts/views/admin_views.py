import logging
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from django.utils import timezone

from apps.accounts.models.admin_models import PlatformAdmins
from apps.accounts.permissions import IsPlatformAdmin
from apps.accounts.serializers.admin_serializers import (
    PlatformAdminLoginSerializer,
    PlatformAdminSerializer,
    UserRegistrationSerializer,
)

logger = logging.getLogger(__name__)


class PlatformAdminViewSet(viewsets.ModelViewSet):

    queryset = PlatformAdmins._default_manager.all()
    serializer_class = PlatformAdminSerializer
    permission_classes = [permissions.AllowAny]

    def get_serializer_class(self):
        if self.action == "create":
            return UserRegistrationSerializer
        elif self.action == "login":
            return PlatformAdminLoginSerializer
        return self.serializer_class

    @action(detail=False, methods=["post"], permission_classes=[permissions.AllowAny])
    def login(self, request):
        serializer = PlatformAdminLoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        try:
            user = PlatformAdmins._default_manager.get(email=email)

            is_valid = user.check_password(password)

            if not is_valid:
                return Response(
                    {"error": "Invalid credentials."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )

            user.last_login = timezone.now()
            user.save(update_fields=["last_login"])

            refresh = RefreshToken()
            refresh["user_id"] = str(user.id)
            refresh["email"] = user.email
            refresh["type"] = "platform_admin"

            return Response(
                {
                    "user": PlatformAdminSerializer(user).data,
                    "tokens": {
                        "refresh": str(refresh),
                        "access": str(refresh.access_token),
                    },
                },
                status=status.HTTP_200_OK,
            )
        except PlatformAdmins.DoesNotExist:
            return Response(
                {"error": "Invalid credentials."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

    @action(detail=False, methods=["get"], permission_classes=[IsPlatformAdmin])
    def admin_details(self, request):
        """Get current platform admin details"""
        if not isinstance(request.user, PlatformAdmins):
            return Response(
                {"error": "Only platform admins can access their details."},
                status=status.HTTP_403_FORBIDDEN,
            )

        admin = request.user
        
        admin_data = {
            "id": admin.id,
            "email": admin.email,
            "username": admin.username,
            "first_name": admin.first_name,
            "last_name": admin.last_name,
            "phone_number": admin.phone_number,
            "is_verified": admin.is_verified,
            "is_active": admin.is_active,
            "created_at": admin.created_at,
            "updated_at": admin.updated_at,
            "last_login": admin.last_login,
        }

        return Response(
            {
                "message": "Platform admin details retrieved successfully.",
                "admin": admin_data,
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["patch"], permission_classes=[IsPlatformAdmin])
    def update_admin_details(self, request):
        """Update current platform admin details"""
        if not isinstance(request.user, PlatformAdmins):
            return Response(
                {"error": "Only platform admins can update their details."},
                status=status.HTTP_403_FORBIDDEN,
            )

        admin = request.user

        allowed_fields = ["first_name", "last_name", "phone_number"]
        update_data = {}
        
        for field in allowed_fields:
            if field in request.data:
                update_data[field] = request.data[field]

        if not update_data:
            return Response(
                {"error": "No valid fields provided for update. Allowed fields: first_name, last_name, phone_number"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            for field, value in update_data.items():
                setattr(admin, field, value)
            
            admin.save(update_fields=list(update_data.keys()))

            updated_data = {
                "id": admin.id,
                "email": admin.email,
                "username": admin.username,
                "first_name": admin.first_name,
                "last_name": admin.last_name,
                "phone_number": admin.phone_number,
                "is_verified": admin.is_verified,
                "is_active": admin.is_active,
                "created_at": admin.created_at,
                "updated_at": admin.updated_at,
                "last_login": admin.last_login,
            }

            return Response(
                {
                    "message": "Platform admin details updated successfully.",
                    "admin": updated_data,
                },
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            return Response(
                {"error": f"Failed to update admin details: {str(e)}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            ) 