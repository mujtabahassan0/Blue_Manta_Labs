import os
from datetime import timedelta

import requests
from django.db import models
from django.utils import timezone

from apps.accounts.models.organization_models import Organization
from .choices import Provider_Choices
from ..utils import encrypt_token, decrypt_token, is_token_expired, refresh_calendly_token


class Integration(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE)
    provider = models.CharField(max_length=255, choices=Provider_Choices.choices)
    config_blob = models.JSONField(default=dict, blank=True)
    access_token = models.TextField(null=True, blank=True)
    refresh_token = models.TextField(null=True, blank=True)
    connected_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("organization", "provider")
        verbose_name = "Integration"
        verbose_name_plural = "Integrations"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._loaded_values = {
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
        }

    def save(self, *args, **kwargs):
        if self.provider == Provider_Choices.PIPEDREAM:
            super().save(*args, **kwargs)
            self._loaded_values = {
                "access_token": self.access_token,
                "refresh_token": self.refresh_token,
            }
            return

        if self._state.adding or self.access_token != self._loaded_values.get(
            "access_token", None
        ):
            if self.access_token:
                self.access_token = encrypt_token(self.access_token)
        if self.refresh_token and (
            self._state.adding
            or self.refresh_token != self._loaded_values.get("refresh_token", None)
        ):
            if self.refresh_token:
                self.refresh_token = encrypt_token(self.refresh_token)
        super().save(*args, **kwargs)
        self._loaded_values = {
            "access_token": self.access_token,
            "refresh_token": self.refresh_token,
        }

    def is_token_expired(self):
        return is_token_expired(self.expires_at, self.provider)

    def refresh_access_token(self):
        if self.provider == Provider_Choices.PIPEDREAM:
            raise Exception("Token refresh not applicable for webhook integrations")

        if not self.get_refresh_token():
            raise Exception("No refresh token available")

        if self.provider == Provider_Choices.CALENDLY:
            token_info = refresh_calendly_token(self.get_refresh_token())
        else:
            raise Exception(
                f"Token refresh not implemented for provider: {self.provider}"
            )

        try:
            self.access_token = token_info["access_token"]
            if "refresh_token" in token_info:
                self.refresh_token = token_info["refresh_token"]

            if "expires_in" in token_info:
                self.expires_at = timezone.now() + timedelta(
                    seconds=token_info["expires_in"]
                )

            self.save()

            return token_info["access_token"]

        except Exception as e:
            self.is_active = False
            self.save()
            raise Exception(f"Failed to refresh token: {str(e)}")

    def get_access_token(self):
        if self.provider == Provider_Choices.PIPEDREAM:
            return None

        if self.is_token_expired():
            if self.get_refresh_token():
                try:
                    return self.refresh_access_token()
                except Exception as e:
                    print(f"Token refresh failed: {str(e)}")
                    pass
            else:
                self.is_active = False
                self.save()

        return decrypt_token(self.access_token) if self.access_token else None

    def get_refresh_token(self):
        if self.provider == Provider_Choices.PIPEDREAM:
            return None
        if not self.refresh_token:
            return None
        return decrypt_token(self.refresh_token)

    def __str__(self):
        return f"{self.provider.title()} Integration for {self.organization}" 