#!/bin/bash

# Blue Manta EC2 Deployment Script
# Run this script on your EC2 instance after setup

set -e  # Exit on any error

echo "🚀 Deploying Blue Manta to EC2..."

# Navigate to application directory
cd /opt/blue-manta

# Clone repository (if not already done)
if [ ! -d ".git" ]; then
    echo "📥 Cloning repository..."
    git clone https://github.com/your-username/blue-manta.git .
fi

# Pull latest changes
echo "📥 Pulling latest changes..."
git pull origin main

# Create environment file if it doesn't exist
if [ ! -f ".env" ]; then
    echo "📝 Creating environment file..."
    cp env.production.template .env
    echo "⚠️  Please edit .env file with your production values before continuing"
    echo "📋 Required variables:"
    echo "   - SECRET_KEY"
    echo "   - ALLOWED_HOSTS"
    echo "   - DATABASE_URL"
    echo "   - OPENAI_API_KEY"
    echo "   - Other API keys as needed"
    read -p "Press Enter after editing .env file..."
fi

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p staticfiles media logs nginx/certbot/conf nginx/certbot/www

# Set proper permissions
echo "🔐 Setting permissions..."
chmod 600 .env
chmod -R 755 staticfiles media

# Build and start containers
echo "🐳 Building and starting containers..."
docker-compose down
docker-compose build --no-cache
docker-compose up -d

# Wait for containers to be ready
echo "⏳ Waiting for containers to be ready..."
sleep 30

# Run migrations
echo "🗄️  Running database migrations..."
docker-compose exec web python manage.py migrate --noinput

# Create default admin user
echo "👤 Creating default admin user..."
docker-compose exec web python manage.py create_default_admin

# Collect static files
echo "📦 Collecting static files..."
docker-compose exec web python manage.py collectstatic --noinput

# Create superuser if needed
echo "👤 Creating superuser..."
docker-compose exec web python manage.py shell -c "
from django.contrib.auth import get_user_model
User = get_user_model()
if not User.objects.filter(username='admin').exists():
    User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
    print('Superuser created: admin/admin123')
else:
    print('Superuser already exists')
"

# Check container status
echo "📊 Checking container status..."
docker-compose ps

echo "✅ Deployment complete!"
echo "🌐 Your application should be available at:"
echo "   HTTP:  http://$(curl -s http://169.254.169.254/latest/meta-data/public-ipv4)"
echo "   HTTPS: https://$(curl -s http://169.254.169.254/latest/meta-data/public-ipv4)"
echo ""
echo "📋 Useful commands:"
echo "   View logs: docker-compose logs -f"
echo "   Restart: docker-compose restart"
echo "   Stop: docker-compose down"
echo "   Update: git pull && docker-compose up -d --build" 