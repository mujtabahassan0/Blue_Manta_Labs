from django.apps import AppConfig


class LeadsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.Leads"
    verbose_name = 'Lead Management'
    
    def ready(self):
        import apps.Leads.signals
        