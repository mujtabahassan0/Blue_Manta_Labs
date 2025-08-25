from django.db import models
from apps.accounts.models.organization_models import Organization
from apps.chatbots.models.chatbot import Chatbot
from apps.chatbots.models.visitor import Visitor
from django.utils.translation import gettext_lazy as _


class Lead(models.Model):
    """Lead model to track leads captured from chatbot interactions"""
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name='leads')
    chatbot = models.ForeignKey(Chatbot, on_delete=models.CASCADE, related_name='leads')
    visitor = models.ForeignKey(Visitor, on_delete=models.CASCADE, related_name='leads')
    
    # Lead information
    name = models.CharField(max_length=255)
    email = models.EmailField()
    phone = models.CharField(max_length=20, null=True, blank=True)
    company = models.CharField(max_length=255, null=True, blank=True)
    message = models.TextField(null=True, blank=True)
    
    # Lead status
    LEAD_STATUS_CHOICES = [
        ('new', 'New'),
        ('contacted', 'Contacted'),
        ('qualified', 'Qualified'),
        ('converted', 'Converted'),
        ('lost', 'Lost'),
    ]
    
    status = models.CharField(
        max_length=20, 
        choices=LEAD_STATUS_CHOICES, 
        default='new'
    )
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    # HubSpot integration (keeping fields for backwards compatibility but not using them)
    hubspot_contact_id = models.CharField(max_length=255, null=True, blank=True)
    synced_to_hubspot = models.BooleanField(default=False, null=True, blank=True)
    synced_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = _("Lead")
        verbose_name_plural = _("Leads")
        db_table = "leads"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} - {self.email}"