from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import models
from apps.integrations.models.outbound_event import OutboundEvent
from apps.integrations.models.integration import Integration
from apps.integrations.models.choices import Provider_Choices
from apps.integrations.dispatcher import run_batch, dispatch_event
from apps.integrations.tasks import run_webhook_dispatcher


class Command(BaseCommand):
    help = 'Debug Pipedream webhook integration system'

    def add_arguments(self, parser):
        parser.add_argument(
            '--process-batch',
            action='store_true',
            help='Process a batch of pending events manually',
        )
        parser.add_argument(
            '--process-event',
            type=int,
            help='Process a specific event by ID',
        )
        parser.add_argument(
            '--status-only',
            action='store_true',
            help='Show status summary only',
        )

    def handle(self, *args, **options):
        self.stdout.write(
            self.style.SUCCESS('🔍 PIPEDREAM WEBHOOK DEBUG TOOL')
        )
        self.stdout.write('=' * 60)

        if options['process_event']:
            self.process_specific_event(options['process_event'])
            return

        if options['process_batch']:
            self.process_batch()
            return

        # Show status by default
        self.show_integration_status()
        self.show_event_status()
        self.show_failed_events()
        self.show_pending_events()

        if not options['status_only']:
            self.show_manual_actions()

    def show_integration_status(self):
        """Check Pipedream integration configurations"""
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write('  PIPEDREAM INTEGRATION STATUS')
        self.stdout.write('=' * 60)

        integrations = Integration.objects.filter(
            provider=Provider_Choices.PIPEDREAM
        ).select_related('organization')

        if not integrations.exists():
            self.stdout.write(
                self.style.ERROR('❌ No Pipedream integrations found!')
            )
            return

        for integration in integrations:
            status_icon = "✅" if integration.is_active else "❌"
            config = integration.config_blob or {}
            has_url = bool(config.get('url'))
            has_secret = bool(config.get('secret'))

            self.stdout.write(
                f"{status_icon} Org: {integration.organization.id} | "
                f"Active: {integration.is_active} | "
                f"URL: {'✓' if has_url else '✗'} | "
                f"Secret: {'✓' if has_secret else '✗'}"
            )

            if integration.is_active and (not has_url or not has_secret):
                self.stdout.write(
                    self.style.WARNING('   ⚠️  Missing configuration for active integration!')
                )

            if has_url:
                url = config.get('url', '')
                self.stdout.write(f"   URL: {url[:50]}{'...' if len(url) > 50 else ''}")

    def show_event_status(self):
        """Check OutboundEvent status summary"""
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write('  OUTBOUND EVENT STATUS')
        self.stdout.write('=' * 60)

        # Overall stats
        total_events = OutboundEvent.objects.count()
        pending_events = OutboundEvent.objects.filter(status=OutboundEvent.STATUS_PENDING).count()
        delivered_events = OutboundEvent.objects.filter(status=OutboundEvent.STATUS_DELIVERED).count()
        failed_events = OutboundEvent.objects.filter(status=OutboundEvent.STATUS_FAILED).count()

        self.stdout.write(f"Total Events: {total_events}")
        self.stdout.write(f"  📤 Pending:   {pending_events}")
        self.stdout.write(f"  ✅ Delivered: {delivered_events}")
        self.stdout.write(f"  ❌ Failed:    {failed_events}")

        # Recent events
        recent_events = OutboundEvent.objects.order_by('-created_at')[:10]
        if recent_events:
            self.stdout.write(f"\nRecent Events (last 10):")
            for event in recent_events:
                age = timezone.now() - event.created_at
                age_str = f"{age.total_seconds()/60:.1f}m ago"
                if age.days > 0:
                    age_str = f"{age.days}d {age.seconds//3600}h ago"

                status_icon = {"pending": "📤", "delivered": "✅", "failed": "❌"}.get(event.status, "❓")
                self.stdout.write(
                    f"  {status_icon} ID:{event.id} | {event.event_type} | "
                    f"Org:{event.organization_id} | Attempts:{event.attempts} | {age_str}"
                )

    def show_failed_events(self):
        """Show details of failed events"""
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write('  FAILED EVENTS DETAILS')
        self.stdout.write('=' * 60)

        failed_events = OutboundEvent.objects.filter(
            status=OutboundEvent.STATUS_FAILED
        ).order_by('-last_attempt_at')[:5]

        if not failed_events:
            self.stdout.write(
                self.style.SUCCESS('✅ No failed events found!')
            )
            return

        for event in failed_events:
            self.stdout.write(f"\n❌ Event ID: {event.id}")
            self.stdout.write(f"   Type: {event.event_type}")
            self.stdout.write(f"   Organization: {event.organization_id}")
            self.stdout.write(f"   Attempts: {event.attempts}")
            self.stdout.write(f"   Last Error: {event.last_error}")
            self.stdout.write(f"   Response Code: {event.response_code}")
            self.stdout.write(f"   Last Attempt: {event.last_attempt_at}")

    def show_pending_events(self):
        """Show pending events that should be processed"""
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write('  PENDING EVENTS READY FOR PROCESSING')
        self.stdout.write('=' * 60)

        now = timezone.now()
        ready_events = OutboundEvent.objects.filter(
            status=OutboundEvent.STATUS_PENDING
        ).filter(
            models.Q(next_retry_at__isnull=True) | models.Q(next_retry_at__lte=now)
        ).order_by('created_at')[:10]

        if not ready_events:
            self.stdout.write(
                self.style.SUCCESS('✅ No pending events ready for processing!')
            )
            return

        for event in ready_events:
            self.stdout.write(
                f"📤 ID:{event.id} | {event.event_type} | "
                f"Org:{event.organization_id} | Attempts:{event.attempts}"
            )
            if event.next_retry_at:
                self.stdout.write(f"   Next retry: {event.next_retry_at}")

    def show_manual_actions(self):
        """Show available manual actions"""
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write('  MANUAL ACTIONS')
        self.stdout.write('=' * 60)
        self.stdout.write("Available options:")
        self.stdout.write("  python manage.py debug_pipedream --process-batch")
        self.stdout.write("  python manage.py debug_pipedream --process-event EVENT_ID")
        self.stdout.write("  python manage.py debug_pipedream --status-only")

    def process_batch(self):
        """Manually process a batch of events"""
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write('  MANUAL BATCH PROCESSING')
        self.stdout.write('=' * 60)

        try:
            self.stdout.write("Processing batch manually...")
            processed = run_batch(limit=10)
            self.stdout.write(
                self.style.SUCCESS(f"✅ Processed {processed} events")
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"❌ Error processing batch: {str(e)}")
            )

    def process_specific_event(self, event_id):
        """Manually process a specific event"""
        self.stdout.write('\n' + '=' * 60)
        self.stdout.write(f'  MANUAL EVENT PROCESSING - ID: {event_id}')
        self.stdout.write('=' * 60)

        try:
            self.stdout.write(f"Processing event {event_id} manually...")
            dispatch_event(event_id)

            # Check updated status
            event = OutboundEvent.objects.get(id=event_id)
            status_icon = {"pending": "📤", "delivered": "✅", "failed": "❌"}.get(event.status, "❓")
            self.stdout.write(f"{status_icon} Event {event_id} status: {event.status}")
            if event.last_error:
                self.stdout.write(f"   Last error: {event.last_error}")

        except OutboundEvent.DoesNotExist:
            self.stdout.write(
                self.style.ERROR(f"❌ Event {event_id} not found!")
            )
        except Exception as e:
            self.stdout.write(
                self.style.ERROR(f"❌ Error processing event {event_id}: {str(e)}")
            ) 