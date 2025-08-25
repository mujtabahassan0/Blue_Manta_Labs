from django.db import models
from apps.accounts.models.organization_models import Organization
from django.utils.translation import gettext_lazy as _
from ..s3_config import ChatbotLogoS3Storage, ChatbotImageS3Storage
from ..services import chatbot_logo_upload_path, chatbot_image_upload_path


class Chatbot(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    logo = models.ImageField(storage=ChatbotLogoS3Storage(), upload_to=chatbot_logo_upload_path, null=True, blank=True)
    system_prompt = models.TextField()
    text_prompt = models.JSONField(null=True, blank=True, help_text=_("Text prompt in multiple languages. Format: {'tp_es': 'Spanish text', 'tp_eng': 'English text'}"),default=dict)
    
    header_color = models.CharField(max_length=7, null=True, blank=True, help_text=_("Header color in hex format (e.g., #FF0000)"))
    user_message_bubble_color = models.CharField(max_length=7, null=True, blank=True, help_text=_("User message bubble color in hex format (e.g., #FF0000)"))
    bot_message_bubble_color = models.CharField(max_length=7, null=True, blank=True, help_text=_("Bot message bubble color in hex format (e.g., #FF0000)"))
    user_text_color = models.CharField(max_length=7, null=True, blank=True, help_text=_("User text color in hex format (e.g., #FF0000)"))
    bot_text_color = models.CharField(max_length=7, null=True, blank=True, help_text=_("Bot text color in hex format (e.g., #FF0000)"))
    send_button_color = models.CharField(max_length=7, null=True, blank=True, help_text=_("Send button color in hex format (e.g., #FF0000)"))
    
    image=models.ImageField(storage=ChatbotImageS3Storage(), upload_to=chatbot_image_upload_path, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("Chatbot")
        verbose_name_plural = _("Chatbots")
        db_table = "chatbots"

    def __str__(self):
        return self.name 