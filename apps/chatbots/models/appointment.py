from django.db import models
from django.utils.translation import gettext_lazy as _
from .chatbot import Chatbot
from .visitor import Visitor


class Appointment_Status_Choices(models.TextChoices):
    SCHEDULED = "scheduled"
    RESCHEDULED = "rescheduled"
    CANCELLED = "cancelled"


class Appointment(models.Model):
    chatbot_id = models.ForeignKey(Chatbot, on_delete=models.CASCADE)
    visitor_id = models.ForeignKey(Visitor, on_delete=models.CASCADE)
    scheduled_for = models.DateTimeField()
    calendly_event_id = models.CharField(max_length=255)
    status = models.CharField(max_length=255, choices=Appointment_Status_Choices.choices)
    reschedule_url = models.URLField(null=True, blank=True)
    cancel_url = models.URLField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("Appointment")
        verbose_name_plural = _("Appointments")
        db_table = "appointments" 