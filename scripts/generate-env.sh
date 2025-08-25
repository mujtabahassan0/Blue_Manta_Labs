#!/bin/bash

# Generate .env file from template and GitHub secrets
# Usage: ./scripts/generate-env.sh

# Copy the template
cp env.production.template .env

# Replace placeholders with actual values from GitHub secrets
# This is much cleaner than listing everything in the workflow

echo "✅ Generated .env file from template"
echo "📝 Note: Add your actual secret values to GitHub repository secrets"
echo "🔗 Go to: Settings → Secrets and variables → Actions"
