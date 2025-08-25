from django.contrib import admin
from .models import Lead


@admin.register(Lead)
class LeadAdmin(admin.ModelAdmin):
    list_display = ['name', 'email', 'organization', 'chatbot', 'status', 'created_at']
    list_filter = ['status', 'created_at', 'organization', 'chatbot']
    search_fields = ['name', 'email', 'company', 'message']
    readonly_fields = ['created_at', 'updated_at']
