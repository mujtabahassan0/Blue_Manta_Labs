from django.db import models
from django.utils.translation import gettext_lazy as _
from .conversation import Conversation


class Sender_Choices(models.TextChoices):
    VISITOR = "visitor"
    BOT = "bot"


class Message(models.Model):
    conversation_id = models.ForeignKey(Conversation, on_delete=models.CASCADE)
    sender = models.CharField(max_length=255, choices=Sender_Choices.choices)
    content = models.TextField()
    sent_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("Message")
        verbose_name_plural = _("Messages")
        db_table = "messages" 