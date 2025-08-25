#!/bin/bash

echo "🔧 FIXING CELERY BEAT RESTART ISSUE"
echo "=================================="

echo "📋 Current container status:"
docker-compose ps

echo ""
echo "🛑 Stopping containers to apply fixes..."
docker-compose down

echo ""
echo "🚀 Rebuilding and starting containers..."
docker-compose up -d --build

echo ""
echo "⏰ Waiting 30 seconds for containers to stabilize..."
sleep 30

echo ""
echo "📋 New container status:"
docker-compose ps

echo ""
echo "🔍 Checking Celery Beat logs (last 20 lines):"
docker logs blue_manta_staging-celerybeat-1 --tail 20

echo ""
echo "✅ Testing Celery Beat status:"
docker exec blue_manta_staging-celerybeat-1 ps aux | grep celery || echo "⚠️  Container might not be ready yet"

echo ""
echo "🔍 Testing periodic tasks in database:"
docker exec blue_manta_staging-web-1 python manage.py shell -c "
from django_celery_beat.models import PeriodicTask
tasks = PeriodicTask.objects.filter(enabled=True)
print(f'Enabled periodic tasks: {tasks.count()}')
for task in tasks:
    print(f'  - {task.name}: {task.task}')
"

echo ""
echo "🧪 Testing task dispatch manually:"
docker exec blue_manta_staging-web-1 python manage.py shell -c "
from apps.chatbots.tasks import end_inactive_conversations
from apps.integrations.tasks import run_webhook_dispatcher

print('Testing conversation task...')
try:
    result = end_inactive_conversations.delay()
    print(f'✅ Conversation task dispatched: {result.id}')
except Exception as e:
    print(f'❌ Conversation task failed: {e}')

print('Testing Pipedream task...')
try:
    result = run_webhook_dispatcher.delay()
    print(f'✅ Pipedream task dispatched: {result.id}')
except Exception as e:
    print(f'❌ Pipedream task failed: {e}')
"

echo ""
echo "📊 Final container status check:"
docker-compose ps

echo ""
if docker-compose ps | grep -q "Restarting"; then
    echo "❌ Some containers are still restarting. Check logs:"
    echo "   docker logs blue_manta_staging-celerybeat-1 -f"
else
    echo "✅ All containers appear stable!"
    echo ""
    echo "🎯 Next steps:"
    echo "1. Monitor logs: docker logs blue_manta_staging-celerybeat-1 -f"
    echo "2. Check Pipedream logs: docker logs blue_manta_staging-celery-1 -f | grep PIPEDREAM"
    echo "3. Run debug command: docker exec blue_manta_staging-web-1 python manage.py debug_pipedream"
fi 