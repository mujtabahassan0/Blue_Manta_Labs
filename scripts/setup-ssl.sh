#!/bin/bash

# SSL Certificate Setup Script for Blue Manta
# Run this script after your domain is pointing to your EC2 instance

set -e  # Exit on any error

echo "🔒 Setting up SSL certificates..."

# Check if domain is provided
if [ -z "$1" ]; then
    echo "❌ Please provide your domain name"
    echo "Usage: ./scripts/setup-ssl.sh your-domain.com"
    exit 1
fi

DOMAIN=$1

echo "🌐 Setting up SSL for domain: $DOMAIN"

# Navigate to application directory
cd /opt/blue-manta

# Create certbot directories
mkdir -p nginx/certbot/conf nginx/certbot/www

# Stop nginx temporarily
echo "⏸️  Stopping nginx..."
docker-compose stop nginx

# Get initial certificate
echo "📜 Requesting SSL certificate..."
docker-compose run --rm certbot certonly \
    --webroot \
    --webroot-path=/var/www/certbot \
    --email admin@$DOMAIN \
    --agree-tos \
    --no-eff-email \
    -d $DOMAIN

# Update nginx configuration with your domain
echo "📝 Updating nginx configuration..."
sed -i "s/bestaging.employic.ai/$DOMAIN/g" nginx/conf/default.conf
sed -i "s/bluemanta.cortechsocial.com/$DOMAIN/g" nginx/conf/default.conf

# Start nginx
echo "▶️  Starting nginx..."
docker-compose up -d nginx

# Test certificate renewal
echo "🔄 Testing certificate renewal..."
docker-compose run --rm certbot renew --dry-run

echo "✅ SSL setup complete!"
echo "🔒 Your site should now be available at: https://$DOMAIN"
echo ""
echo "📋 Certificate will auto-renew every 60 days"
echo "📋 To manually renew: docker-compose run --rm certbot renew" 