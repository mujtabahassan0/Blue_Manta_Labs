from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.chatbots.models.visitor import Visitor
from apps.chatbots.models.chatbot import Chatbot
from .models import Lead
import logging

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Visitor)
def create_lead_from_visitor(sender, instance, created, **kwargs):
    try:
        if instance.name and instance.email:
            chatbot = Chatbot.objects.filter(organization=instance.organization_id).first()
            
            if chatbot:
                existing_lead = Lead.objects.filter(
                    visitor=instance,
                    chatbot=chatbot
                ).first()
                
                if not existing_lead:
                    lead = Lead.objects.create(
                        organization=instance.organization_id,
                        chatbot=chatbot,
                        visitor=instance,
                        name=instance.name,
                        email=instance.email,
                        phone=getattr(instance, 'phone', ''),
                        company=getattr(instance, 'company', ''),
                        status='new'
                    )
                    logger.info(f"Created lead {lead.id} for visitor {instance.id}")
                else:
                    existing_lead.name = instance.name
                    existing_lead.email = instance.email
                    existing_lead.save()
                    logger.info(f"Updated existing lead {existing_lead.id} for visitor {instance.id}")
            else:
                logger.warning(f"No chatbot found for organization {instance.organization_id.id}")
                
    except Exception as e:
        logger.error(f"Error creating lead for visitor {instance.id}: {str(e)}") 