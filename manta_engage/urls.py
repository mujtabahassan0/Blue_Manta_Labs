"""
URL configuration for Manta Engage project.
"""
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path


urlpatterns = [
    # Health check endpoints
    path("", include("apps.common.urls")),
    # Admin
    path("admin/", admin.site.urls),
    # API Documentation
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
    # API endpoints
    path("api/v1/auth/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.chatbots.urls")),
    path("api/v1/integrations/", include("apps.integrations.urls")),
    # path("api/v1/hubspot/", include("apps.Hubspot.urls")),
    path("api/v1/leads/", include("apps.Leads.urls")),
    path("api/v1/", include("apps.documents.urls")),
    path("api/v1/", include("apps.dashboard.urls")),
]

# Serve media files in development
if settings.DEBUG:
    if settings.MEDIA_URL and settings.MEDIA_ROOT:
        urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    if settings.STATIC_URL and settings.STATIC_ROOT:
        urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)

    # Debug toolbar
    if "debug_toolbar" in settings.INSTALLED_APPS:
        import debug_toolbar

        urlpatterns = [
            path("__debug__/", include(debug_toolbar.urls)),
        ] + urlpatterns

    # Silk profiler
    if "silk" in settings.INSTALLED_APPS:
        urlpatterns += [path("silk/", include("silk.urls", namespace="silk"))]

# Admin site customization
admin.site.site_header = "Manta Engage Administration"
admin.site.site_title = "Manta Engage Admin"
admin.site.index_title = "Welcome to Manta Engage Administration"
