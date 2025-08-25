from django.db import models
from apps.accounts.models.organization_models import Organization


class Visitor(models.Model):
    organization_id = models.ForeignKey(Organization, on_delete=models.CASCADE)
    anon_id = models.CharField(max_length=255)
    ip_address = models.CharField(max_length=255)
    email = models.EmailField(null=True, blank=True)
    name = models.CharField(max_length=255, null=True, blank=True)
    first_seen_at = models.DateTimeField(auto_now_add=True) 