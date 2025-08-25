from django.db import models


class Provider_Choices(models.TextChoices):
    CALENDLY = "calendly"
    PIPEDREAM = "pipedream_webhook" 