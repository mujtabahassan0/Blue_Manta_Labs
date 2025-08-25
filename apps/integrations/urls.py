from rest_framework.routers import DefaultRouter

from django.urls import include, path

from .views.calendly_views import CalendlyIntegrationViewSet
from .views.pipedream_views import PipedreamIntegrationViewSet
from .views.outbound_event_views import OutboundEventViewSet

app_name = "integrations"

router = DefaultRouter()
router.register(r"calendly", CalendlyIntegrationViewSet, basename="calendly")
router.register(r"pipedream", PipedreamIntegrationViewSet, basename="pipedream")
router.register(
    r"outbound-events", OutboundEventViewSet, basename="outbound-events"
)

urlpatterns = [
    path("", include(router.urls)),
]
