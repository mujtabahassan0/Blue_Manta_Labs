from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from apps.accounts.permissions import IsPlatformAdmin, IsOrganizationOrPlatformAdmin
from apps.chatbots.models.chatbot import Chatbot
from apps.chatbots.models.conversation import Conversation
from apps.chatbots.models.datasource import DataSource
from apps.Leads.models import Lead
from apps.chatbots.serializers.conversation import ConversationSerializer
from django.db.models import Count
from django.db.models import F, ExpressionWrapper, DurationField
from apps.integrations.models.integration import Integration
from apps.integrations.models.choices import Provider_Choices
from django.utils import timezone
from datetime import timedelta
import requests
from apps.accounts.models.organization_models import Organization
from apps.accounts.models.admin_models import PlatformAdmins

class DashboardViewSet(viewsets.ViewSet):

    @action(detail=False, methods=["get"], url_path="organization-dashboard", permission_classes=[IsOrganizationOrPlatformAdmin])
    def organization_dashboard(self, request):
        user = request.user
        org_id = request.query_params.get('organization_id')
        
        if org_id:
            if not isinstance(user, PlatformAdmins):
                return Response({'detail': 'Not authorized. Only platform admins can query by organization_id.'}, status=status.HTTP_403_FORBIDDEN)
            try:
                organization = Organization.objects.get(id=org_id)
            except Organization.DoesNotExist:
                return Response({'detail': 'Organization not found.'}, status=status.HTTP_404_NOT_FOUND)
        elif isinstance(user, Organization):
            organization = user
        else:
            return Response({'detail': 'Not authorized.'}, status=status.HTTP_403_FORBIDDEN)

        chatbot_ids = Chatbot.objects.filter(organization=organization).values_list('id', flat=True)
        total_conversations = Conversation.objects.filter(chatbot_id__in=chatbot_ids).count()

        total_leads = Lead.objects.filter(organization=organization, chatbot__in=chatbot_ids).count()

        try:
            integration = Integration.objects.get(
                organization=organization,
                provider=Provider_Choices.CALENDLY,
                is_active=True,
            )
            meetings_url = "https://api.calendly.com/scheduled_events"
            headers = {
                "Authorization": f"Bearer {integration.get_access_token()}",
                "Content-Type": "application/json",
            }
            start_date = (timezone.now() - timedelta(days=30)).isoformat()
            end_date = (timezone.now() + timedelta(days=60)).isoformat()
            params = {
                "user": integration.config_blob["user_uri"],
                "min_start_time": start_date,
                "max_start_time": end_date,
                "status": "active",
            }
            response = requests.get(meetings_url, headers=headers, params=params)
            response.raise_for_status()
            meetings_data = response.json()
            meetings_booked = len(meetings_data.get("collection", []))
        except Integration.DoesNotExist:
            meetings_booked = 0
        except Exception as e:
            meetings_booked = 0

        active_chatbots = Chatbot.objects.filter(organization=organization).count()

        data_source_count = DataSource.objects.filter(chatbot_id__in=chatbot_ids).count()

        top_chatbots = (
            Chatbot.objects.filter(organization=organization)
            .annotate(message_count=Count('conversation__message'))
            .order_by('-message_count')[:3]
        )
        top_performing_chatbots = [
            {
                'id': bot.id,
                'name': bot.name,
                'message_count': bot.message_count
            } for bot in top_chatbots
        ]

        lead_conversion_rate = (total_leads / total_conversations * 100) if total_conversations > 0 else 0

        recent_conversations = (
            Conversation.objects.filter(chatbot_id__in=chatbot_ids)
            .order_by('-started_at')[:5]
        )
        recent_chats_summary = ConversationSerializer(recent_conversations, many=True).data

        durations = (
            Conversation.objects
            .filter(chatbot_id__in=chatbot_ids, ended_at__isnull=False)
            .annotate(
                duration=ExpressionWrapper(F('ended_at') - F('started_at'), output_field=DurationField())
            )
            .values('duration')
        )
        if durations:
            avg_duration = sum([d['duration'].total_seconds() for d in durations if d['duration'] is not None]) / max(len(durations), 1)
            average_chat_duration = round(avg_duration, 2)
        else:
            average_chat_duration = 0.0

        return Response({
            'total_conversations': total_conversations,
            'leads_captured': total_leads,
            'meetings_booked': meetings_booked,
            'active_chatbots': active_chatbots,
            'data_source_count': data_source_count,
            'top_performing_chatbots': top_performing_chatbots,
            'lead_conversion_rate': round(lead_conversion_rate, 2),
            'recent_chats_summary': recent_chats_summary,
            'average_chat_duration': average_chat_duration,
        }, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"], url_path="admin-dashboard", permission_classes=[IsPlatformAdmin])
    def admin_dashboard(self, request):
        total_organizations = Organization.objects.count()
        total_chatbots = Chatbot.objects.count()
        total_conversations = Conversation.objects.count()
        total_leads = Lead.objects.count()

        end_date = timezone.now().date()
        start_date = end_date - timedelta(days=6)
        
        date_range = []
        current_date = start_date
        while current_date <= end_date:
            date_range.append(current_date)
            current_date += timedelta(days=1)
        
        conversations_by_date = (
            Conversation.objects
            .filter(started_at__date__gte=start_date)
            .extra({'date': "DATE(started_at)"})
            .values('date')
            .annotate(count=Count('id'))
            .order_by('date')
        )
        
        conversation_dict = {item['date']: item['count'] for item in conversations_by_date}
        
        total_conversations_graph = []
        for single_date in date_range:
            date_str = single_date.strftime('%Y-%m-%d')
            count = conversation_dict.get(single_date, 0)
            total_conversations_graph.append({
                'date': date_str,
                'count': count
            })

        orgs = Organization.objects.all()
        meetings_by_org = []
        total_meetings = 0
        for org in orgs:
            try:
                integration = Integration.objects.get(
                    organization=org,
                    provider=Provider_Choices.CALENDLY,
                    is_active=True,
                )
                meetings_url = "https://api.calendly.com/scheduled_events"
                headers = {
                    "Authorization": f"Bearer {integration.get_access_token()}",
                    "Content-Type": "application/json",
                }
                start_date = (timezone.now() - timedelta(days=30)).isoformat()
                end_date = (timezone.now() + timedelta(days=60)).isoformat()
                params = {
                    "user": integration.config_blob["user_uri"],
                    "min_start_time": start_date,
                    "max_start_time": end_date,
                    "status": "active",
                }
                response = requests.get(meetings_url, headers=headers, params=params)
                response.raise_for_status()
                meetings_data = response.json()
                meetings_count = len(meetings_data.get("collection", []))
            except Exception:
                meetings_count = 0
            meetings_by_org.append({
                "organization_name": f"{org.first_name} {org.last_name}",
                "meetings_booked": meetings_count
            })
            total_meetings += meetings_count

        active_orgs = Organization.objects.filter(is_active=True).count()
        inactive_orgs = Organization.objects.filter(is_active=False).count()

        orgs_activity = (
            Organization.objects.annotate(
                chatbot_count=Count('chatbot', distinct=True),
                leads_count=Count('leads', distinct=True)
            )
            .order_by('-chatbot_count', '-leads_count')[:5]
        )
        most_active_orgs = [
            {
                "id": org.id,
                "name": f"{org.first_name} {org.last_name}",
                "chatbot_count": org.chatbot_count,
                "leads_count": org.leads_count
            } for org in orgs_activity
        ]

        return Response({
            "total_organizations": total_organizations,
            "total_chatbots": total_chatbots,
            "total_conversations": total_conversations,
            "total_conversations_graph": total_conversations_graph,
            "total_leads": total_leads,
            "meetings_by_organization": meetings_by_org,
            "total_meetings_booked": total_meetings,
            "active_organizations": active_orgs,
            "inactive_organizations": inactive_orgs,
            "most_active_organizations": most_active_orgs,
        }, status=status.HTTP_200_OK)
        