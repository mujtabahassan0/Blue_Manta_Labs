from rest_framework_simplejwt.views import TokenRefreshView
from rest_framework.routers import DefaultRouter
from django.urls import path, include

from .views.admin_views import PlatformAdminViewSet
from .views.organization_views import OrganizationViewSet

app_name = "accounts"

router = DefaultRouter()
router.register(r'organizations', OrganizationViewSet, basename='organization')
router.register(r'', PlatformAdminViewSet, basename='platform_admin')


urlpatterns = [
    
    path('', include(router.urls)),
    path("token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
]
