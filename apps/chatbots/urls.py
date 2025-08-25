from rest_framework.routers import DefaultRouter
from django.urls import path, include

from .views.chatbot import ChatbotViewSet
from .views.datasource import DataSourceViewSet
from .views.conversation import ConversationViewSet

router = DefaultRouter()
router.register(r'chatbots', ChatbotViewSet, basename='chatbot')
router.register(r'data-sources', DataSourceViewSet, basename='data-source')
router.register(r'conversations', ConversationViewSet, basename='conversation')

urlpatterns = [
    path('', include(router.urls)),
]

