# Manta Engage - Setup & Development Guide

This guide will help you set up the Manta Engage Django backend project for development.

## 🚀 Quick Start

### Prerequisites

- Python 3.9+
- PostgreSQL 12+
- Redis 6+
- Git

### 1. Clone the Repository

```bash
git clone <repository-url>
cd blue-manta-backend
```

### 2. Create Virtual Environment

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment
# On macOS/Linux:
source venv/bin/activate
# On Windows:
venv\Scripts\activate
```

### 3. Install Dependencies

```bash
# Install development dependencies
pip install -r requirements-dev.txt
```

### 4. Environment Configuration

```bash
# Copy environment template
cp env.template .env

# Edit .env file with your configuration
nano .env
```

### 5. Database Setup

```bash
# Create PostgreSQL database
createdb manta_engage_dev

# Run migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser
```

### 6. Start Development Server

```bash
# Start Redis (for caching)
# On macOS:
brew services start redis
# On Linux:
sudo systemctl start redis

# Start Django development server
python manage.py runserver
```

## 🔧 Development Workflow

### Code Quality Setup

```bash
# Install pre-commit hooks
pre-commit install

# Run pre-commit on all files (optional)
pre-commit run --all-files
```

### Running Tests

```bash
# Run all tests
pytest

# Run tests with coverage
pytest --cov=.

# Run specific app tests
pytest apps/accounts/tests/
```

### Code Formatting & Linting

```bash
# Format code with Black
black .

# Sort imports with isort
isort .

# Run linting with Flake8
flake8

# Type checking with MyPy
mypy .

# Security check with Bandit
bandit -r .
```

### Database Operations

```bash
# Create new migration
python manage.py makemigrations

# Apply migrations
python manage.py migrate

# Reset database (development only)
python manage.py flush

# Load sample data
python manage.py loaddata fixtures/sample_data.json
```

### Django Management Commands

```bash
# Create new Django app
python manage.py startapp app_name

# Collect static files
python manage.py collectstatic

# Create superuser
python manage.py createsuperuser

# Django shell
python manage.py shell

# Show URLs
python manage.py show_urls
```

## 📊 API Development

### Testing APIs

```bash
# Start server
python manage.py runserver

# Access API documentation
open http://localhost:8000/api/docs/

# Access admin panel
open http://localhost:8000/admin/
```

### API Endpoints

#### Authentication
- `POST /api/v1/auth/register/` - User registration
- `POST /api/v1/auth/login/` - User login
- `POST /api/v1/auth/token/refresh/` - Token refresh
- `GET /api/v1/auth/profile/` - Get user profile
- `PATCH /api/v1/auth/profile/` - Update user profile

#### Documentation
- `GET /api/docs/` - Swagger UI
- `GET /api/redoc/` - ReDoc
- `GET /api/schema/` - OpenAPI schema

## 🐳 Docker Development (Optional)

### Using Docker Compose

```bash
# Build and start services
docker-compose up --build

# Run in background
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

### Docker Commands

```bash
# Build image
docker build -t manta-engage .

# Run container
docker run -p 8000:8000 manta-engage

# Execute commands in container
docker exec -it container_name python manage.py migrate
```

## 🔍 Debugging

### Django Debug Toolbar

Available in development mode at: `http://localhost:8000/__debug__/`

### Django Silk Profiler

Available in development mode at: `http://localhost:8000/silk/`

### Logging

Logs are written to:
- Console (development)
- `logs/django.log` (production)

### Common Issues

1. **Database Connection Error**
   ```bash
   # Check PostgreSQL is running
   brew services start postgresql
   # or
   sudo systemctl start postgresql
   ```

2. **Redis Connection Error**
   ```bash
   # Check Redis is running
   brew services start redis
   # or
   sudo systemctl start redis
   ```

3. **Migration Issues**
   ```bash
   # Reset migrations (development only)
   python manage.py migrate --fake-initial
   ```

## 📝 Development Guidelines

### Code Style

- Follow PEP 8 guidelines
- Use Black for code formatting (88 character line length)
- Sort imports with isort
- Add docstrings to all functions and classes
- Use type hints where appropriate

### Git Workflow

```bash
# Create feature branch
git checkout -b feature/feature-name

# Make changes and commit
git add .
git commit -m "feat: add new feature"

# Push branch
git push origin feature/feature-name

# Create pull request
```

### Commit Message Format

```
type(scope): description

Types: feat, fix, docs, style, refactor, test, chore
Examples:
- feat(auth): add user registration endpoint
- fix(chatbot): resolve message parsing issue
- docs(readme): update setup instructions
```

### Testing Guidelines

- Write tests for all new features
- Maintain test coverage above 80%
- Use factory_boy for test data generation
- Test both success and error cases

### API Development

- Use DRF serializers for data validation
- Add proper error handling
- Include API documentation with drf-spectacular
- Follow RESTful conventions
- Use appropriate HTTP status codes

## 🚀 Deployment

### Environment Variables

Required environment variables for production:

```bash
DEBUG=False
SECRET_KEY=your-production-secret-key
DATABASE_URL=postgresql://user:pass@host:port/dbname
REDIS_URL=redis://host:port/db
ALLOWED_HOSTS=yourdomain.com,www.yourdomain.com

# Third-party APIs
OPENAI_API_KEY=your-openai-key
HUBSPOT_API_KEY=your-hubspot-key

# AWS S3
AWS_ACCESS_KEY_ID=your-aws-key
AWS_SECRET_ACCESS_KEY=your-aws-secret
AWS_STORAGE_BUCKET_NAME=your-bucket

# Email
EMAIL_HOST_USER=your-email
EMAIL_HOST_PASSWORD=your-password

# Monitoring
SENTRY_DSN=your-sentry-dsn
```

### Production Checklist

- [ ] Set DEBUG=False
- [ ] Configure proper SECRET_KEY
- [ ] Set up PostgreSQL database
- [ ] Configure Redis for caching
- [ ] Set up AWS S3 for file storage
- [ ] Configure email settings
- [ ] Set up Sentry for error monitoring
- [ ] Configure SSL/HTTPS
- [ ] Set up proper logging
- [ ] Set up email configuration
- [ ] Set up monitoring and alerts

## 📚 Additional Resources

- [Django Documentation](https://docs.djangoproject.com/)
- [Django REST Framework](https://www.django-rest-framework.org/)
- [Django Email Documentation](https://docs.djangoproject.com/en/stable/topics/email/)
- [PostgreSQL Documentation](https://www.postgresql.org/docs/)
- [Redis Documentation](https://redis.io/documentation)

## 🆘 Getting Help

- Check the project documentation
- Review existing issues on GitHub
- Ask questions in team Slack channel
- Contact the technical lead: Waleed Amjad

---

Happy coding! 🚀


