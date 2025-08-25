#!/bin/bash

# Real-time log monitoring script for Blue Manta Labs
# This script provides different options to monitor application logs

echo "🔍 Blue Manta Labs - Real-time Log Monitor"
echo "==========================================="

# Function to show usage
show_usage() {
    echo "Usage: $0 [option]"
    echo ""
    echo "Options:"
    echo "  all         - Monitor all application logs (default)"
    echo "  requests    - Monitor only HTTP requests and responses"
    echo "  django      - Monitor Django application logs"
    echo "  celery      - Monitor Celery worker and beat logs"
    echo "  gunicorn    - Monitor Gunicorn web server logs"
    echo "  errors      - Monitor only errors and exceptions"
    echo "  live        - Show live container logs (docker logs)"
    echo ""
    echo "Examples:"
    echo "  $0 all       # Monitor all logs"
    echo "  $0 requests  # Monitor only request/response logs"
    echo "  $0 live      # Monitor live Docker container logs"
}

# Check if running in docker-compose environment
check_docker() {
    if ! docker-compose ps | grep -q "app"; then
        echo "❌ Error: Docker containers are not running."
        echo "Please start the application first with: docker-compose up -d"
        exit 1
    fi
}

# Function to monitor all logs
monitor_all() {
    echo "📊 Monitoring all application logs..."
    echo "Press Ctrl+C to stop monitoring"
    echo ""
    docker-compose exec app tail -f /app/logs/*.log
}

# Function to monitor requests only
monitor_requests() {
    echo "🌐 Monitoring HTTP requests and responses..."
    echo "Press Ctrl+C to stop monitoring"
    echo ""
    docker-compose logs -f app | grep -E "(INCOMING|RESPONSE|🔄|✅|⚠️|❌)"
}

# Function to monitor Django logs
monitor_django() {
    echo "🐍 Monitoring Django application logs..."
    echo "Press Ctrl+C to stop monitoring"
    echo ""
    docker-compose exec app tail -f /app/logs/django.log
}

# Function to monitor Celery logs
monitor_celery() {
    echo "⚡ Monitoring Celery worker and beat logs..."
    echo "Press Ctrl+C to stop monitoring"
    echo ""
    docker-compose exec app tail -f /app/logs/celery_worker.log /app/logs/celery_beat.log
}

# Function to monitor Gunicorn logs
monitor_gunicorn() {
    echo "🌐 Monitoring Gunicorn web server logs..."
    echo "Press Ctrl+C to stop monitoring"
    echo ""
    docker-compose exec app tail -f /app/logs/gunicorn.log
}

# Function to monitor errors only
monitor_errors() {
    echo "🚨 Monitoring errors and exceptions..."
    echo "Press Ctrl+C to stop monitoring"
    echo ""
    docker-compose logs -f app | grep -E "(ERROR|CRITICAL|Exception|Error|❌|💥)"
}

# Function to monitor live Docker logs
monitor_live() {
    echo "📺 Monitoring live Docker container logs..."
    echo "Press Ctrl+C to stop monitoring"
    echo ""
    docker-compose logs -f --tail=50 app
}

# Check if Docker is running
check_docker

# Parse command line argument
case "${1:-all}" in
    "all")
        monitor_all
        ;;
    "requests")
        monitor_requests
        ;;
    "django")
        monitor_django
        ;;
    "celery")
        monitor_celery
        ;;
    "gunicorn")
        monitor_gunicorn
        ;;
    "errors")
        monitor_errors
        ;;
    "live")
        monitor_live
        ;;
    "help"|"-h"|"--help")
        show_usage
        ;;
    *)
        echo "❌ Unknown option: $1"
        echo ""
        show_usage
        exit 1
        ;;
esac 