#!/bin/bash

# Script to migrate environment variables to AWS
# Usage: ./scripts/setup-aws-env.sh [environment]

set -e

ENVIRONMENT=${1:-production}
REGION=${AWS_REGION:-eu-north-1}

echo "Setting up AWS environment variables for: $ENVIRONMENT"
echo "Region: $REGION"

# Check if .env file exists
if [ ! -f .env ]; then
    echo "Error: .env file not found. Please create it first from env.template"
    exit 1
fi

# Function to store parameter
store_parameter() {
    local name=$1
    local value=$2
    local type=${3:-SecureString}

    echo "Storing: $name"
    aws ssm put-parameter \
        --name "/manta-engage/$ENVIRONMENT/$name" \
        --value "$value" \
        --type "$type" \
        --region "$REGION" \
        --overwrite
}

# Function to store secret
store_secret() {
    local name=$1
    local value=$2

    echo "Storing secret: $name"
    aws secretsmanager create-secret \
        --name "manta-engage/$ENVIRONMENT/$name" \
        --secret-string "$value" \
        --region "$REGION" \
        --description "Manta Engage $ENVIRONMENT $name" \
        --force-overwrite-replica-secret
}

# Read .env file and store variables
while IFS='=' read -r key value; do
    # Skip comments and empty lines
    [[ $key =~ ^#.*$ ]] && continue
    [[ -z $key ]] && continue

    # Remove quotes from value
    value=$(echo "$value" | sed 's/^"//;s/"$//;s/^'"'"'//;s/'"'"'$//')

    # Skip if value is empty or template placeholder
    [[ -z $value ]] && continue
    [[ $value =~ your-.*-here ]] && continue

    # Categorize variables
    case $key in
        # Highly sensitive - use Secrets Manager
        SECRET_KEY|JWT_SECRET_KEY|ENCRYPTION_KEY|EMAIL_HOST_PASSWORD|HUBSPOT_CLIENT_SECRET|GOOGLE_CLIENT_SECRET|CALENDLY_CLIENT_SECRET|AWS_SECRET_ACCESS_KEY)
            store_secret "$key" "$value"
            ;;
        # Sensitive - use Parameter Store
        DATABASE_URL|REDIS_URL|OPENAI_API_KEY|HUBSPOT_API_KEY|HUBSPOT_CLIENT_ID|GOOGLE_CLIENT_ID|CALENDLY_CLIENT_ID|AWS_ACCESS_KEY_ID|SENTRY_DSN)
            store_parameter "$key" "$value"
            ;;
        # Non-sensitive - can be in ECS task definition
        DEBUG|ALLOWED_HOSTS|FRONTEND_URL|EMAIL_HOST|EMAIL_PORT|EMAIL_USE_TLS|EMAIL_HOST_USER|DEFAULT_FROM_EMAIL|JWT_ACCESS_TOKEN_LIFETIME|JWT_REFRESH_TOKEN_LIFETIME|AWS_STORAGE_BUCKET_NAME|AWS_S3_REGION_NAME|DJANGO_SETTINGS_MODULE|ADMIN_EMAIL|ADMIN_PASSWORD|ADMIN_USERNAME)
            echo "Non-sensitive variable (will be set in ECS task definition): $key"
            ;;
        *)
            echo "Unknown variable type: $key"
            ;;
    esac
done < .env

echo ""
echo "✅ Environment variables stored successfully!"
echo ""
echo "📋 Next steps:"
echo "1. Update your ECS task definition with the ARNs above"
echo "2. Set non-sensitive variables in ECS task definition environment section"
echo "3. Test your deployment"
echo ""
echo "🔐 Security note: Make sure your ECS task role has permissions to access these parameters/secrets"
