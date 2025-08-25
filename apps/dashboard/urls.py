from rest_framework.routers import DefaultRouter
from .views import DashboardViewSet
from django.urls import path, include

router = DefaultRouter()
router.register(r'dashboard', DashboardViewSet, basename='dashboard')

urlpatterns = [
    path('', include(router.urls)),
]
