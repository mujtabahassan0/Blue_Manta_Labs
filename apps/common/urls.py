from django.urls import path
from . import views

app_name = 'common'

urlpatterns = [
    path('health/', views.health_check, name='health_check'),
    path('health/simple/', views.simple_health_check, name='simple_health_check'),
    path('health/detailed/', views.detailed_health_check, name='detailed_health_check'),
] 