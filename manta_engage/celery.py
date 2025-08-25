import os

from celery import Celery

os.environ.setdefault(
    "DJANGO_SETTINGS_MODULE", "manta_engage.settings.development"
)  # Change to 'production' if needed

app = Celery("manta_engage")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
