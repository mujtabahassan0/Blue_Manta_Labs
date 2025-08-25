FROM python:3.11-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV C_FORCE_ROOT=1
ENV DJANGO_SETTINGS_MODULE=manta_engage.settings.production

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    python3-dev \
    poppler-utils \
    tesseract-ocr \
    supervisor \
    curl \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --upgrade pip && pip install --no-cache-dir -r requirements.txt

# Copy project
COPY . .

# Copy supervisor configuration
COPY supervisord.conf /app/supervisord.conf

# Create directories if they don't exist
RUN mkdir -p media user_files static
RUN mkdir -p /app/logs \
    && touch /app/logs/django.log \
    && touch /app/logs/supervisord.log \
    && touch /app/logs/gunicorn.log \
    && touch /app/logs/celery_worker.log \
    && touch /app/logs/celery_beat.log

# Set proper permissions for logs directory
RUN chmod -R 755 /app/logs

# Collect static files
RUN python manage.py collectstatic --noinput || echo "No static files to collect"

# Expose port
EXPOSE 8000