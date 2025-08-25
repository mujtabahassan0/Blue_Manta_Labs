# Manta Engage - Chatbot Platform Backend

A comprehensive Django REST Framework backend for **Manta Engage**, a chatbot platform tailored for service businesses. This platform enables users to create, customize, and manage chatbots for enhancing their online presence and generating leads.

## 📋 Table of Contents

- [Project Overview](#project-overview)
- [Features](#features)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Setup & Installation](#setup--installation)
- [Configuration](#configuration)
- [API Documentation](#api-documentation)
- [Development Workflow](#development-workflow)
- [Code Quality & Linting](#code-quality--linting)
- [Testing](#testing)
- [Deployment](#deployment)
- [Contributing](#contributing)

## 🎯 Project Overview

Manta Engage is a SaaS platform designed for service businesses to:
- Create and manage multiple chatbots
- Customize chatbot branding and behavior
- Capture leads and sync with HubSpot CRM.
- Integrate with Google Calendar for appointment scheduling
- Track performance analytics and engagement metrics
- Manage customer conversations and chat history

## ✨ Features

### Core Features (MVP)
- **User Authentication & Management**
  - JWT-based authentication
  - User registration and login
  - Profile management with branding customization
  - Password reset functionality

- **Chatbot Management**
  - Multi-chatbot creation and configuration
  - Branding customization (colors, avatars, logos)
  - Data source management for training
  - Live testing capabilities

- **Conversation Management**
  - Real-time chat handling
  - Lead capture forms
  - Chat history storage and viewing
  - Multi-language support

- **Third-party Integrations**
  - HubSpot CRM integration for lead syncing
  - OpenAI API for chatbot intelligence
  - Google Calendar for appointment scheduling

- **Analytics & Reporting**
  - Performance metrics tracking
  - Engagement analytics
  - Lead generation reports
  - Admin dashboard with filtering

## 🛠 Technology Stack

### Backend Framework
- **Django 4.2.7** - Web framework
- **Django REST Framework 3.14.0** - API framework
- **PostgreSQL** - Primary database
- **Redis** - Caching and message broker

### Authentication & Security
- **JWT (Simple JWT)** - Token-based authentication
- **Django CORS Headers** - Cross-origin resource sharing
- **Cryptography** - Security utilities

### Third-party Integrations
- **OpenAI API** - Chatbot intelligence
- **HubSpot API Client** - CRM integration
- **Google API Client** - Calendar integration

### File Storage & Media
- **Pillow** - Image processing
- **Django Storages** - File storage backends
- **Boto3** - AWS S3 integration

### Development & Code Quality
- **Black** - Code formatting
- **isort** - Import sorting
- **Flake8** - Linting
- **MyPy** - Type checking
- **Pre-commit** - Git hooks
- **Pytest** - Testing framework

### Monitoring & Logging
- **Sentry** - Error monitoring
- **Django Debug Toolbar** - Development debugging
- **Django Silk** - Performance profiling

## 📁 Project Structure

```
blue-manta-backend/
├── 📄 Configuration Files
│   ├── requirements.txt              # Production dependencies
│   ├── requirements-dev.txt          # Development dependencies
│   ├── pyproject.toml               # Tool configurations
│   ├── .flake8                      # Linting configuration
│   ├── .pre-commit-config.yaml      # Pre-commit hooks
│   ├── .gitignore                   # Git ignore patterns
│   └── manage.py                    # Django management script
│
├── 🏗️ Django Project (manta_engage/)
│   ├── __init__.py
│   ├── asgi.py                      # ASGI configuration
│   ├── wsgi.py                      # WSGI configuration
│   ├── urls.py                      # Main URL routing
│   └── settings/                    # Environment-specific settings
│       ├── __init__.py
│       ├── base.py                  # Base settings (276 lines)
│       ├── development.py           # Development settings
│       ├── production.py            # Production settings
│       └── test.py                  # Test settings
│
├── 📱 Django Apps (apps/)
│   ├── __init__.py
│   ├── accounts/                    # ✅ User management & authentication
│   ├── chatbots/                    # 🚧 Chatbot creation & management
│   ├── conversations/               # 🚧 Chat handling & history
│   ├── integrations/                # 🚧 Third-party API integrations
│   ├── analytics/                   # 🚧 Performance metrics & reporting
│   └── common/                      # ✅ Shared utilities & base models
│
├── 📁 Static & Media Directories
│   ├── static/                      # Static files
│   ├── templates/                   # Django templates
│   ├── media/                       # User uploaded files
│   └── logs/                        # Application logs
│
└── 🔧 Development Tools
    └── .github/workflows/           # GitHub Actions (future)
```

## 🏗️ Detailed App Structure

### ✅ **accounts/** - User Management (COMPLETE)
```
accounts/
├── __init__.py
├── apps.py                 # Django app configuration
├── models.py              # User & UserProfile models
├── serializers.py         # DRF serializers for auth & profiles
├── views.py               # API views for registration, login, profile
├── urls.py                # URL routing for auth endpoints
├── admin.py               # Django admin configuration
├── permissions.py         # Custom permissions
├── utils.py               # Utility functions
├── signals.py             # Django signals for user creation
├── migrations/            # Database migrations
├── management/commands/   # Custom Django commands
└── tests/                 # Unit tests
```

**Key Features Implemented:**
- Custom User model with email authentication
- User registration with JWT tokens
- Login/logout functionality
- User profile management with branding
- Password change functionality
- Email verification system
- Welcome email automation
- Django admin integration

### ✅ **common/** - Shared Utilities (COMPLETE)
```
common/
├── __init__.py
├── apps.py                # Django app configuration
├── models.py              # Base models (BaseModel, SoftDeleteModel)
├── migrations/            # Database migrations
├── management/commands/   # Custom Django commands
└── tests/                 # Unit tests
```

**Key Features Implemented:**
- BaseModel with created_at/updated_at timestamps
- SoftDeleteModel for soft deletion functionality
- Reusable abstract models for other apps

### 🚧 **chatbots/** - Chatbot Management (STRUCTURE READY)
```
chatbots/
├── __init__.py
├── apps.py                # Django app configuration
├── models.py              # 🚧 Chatbot, DataSource models (to be implemented)
├── serializers.py         # 🚧 Chatbot serializers (to be implemented)
├── views.py               # 🚧 Chatbot CRUD APIs (to be implemented)
├── urls.py                # 🚧 Chatbot endpoints (to be implemented)
├── admin.py               # 🚧 Admin interface (to be implemented)
├── permissions.py         # 🚧 Chatbot permissions (to be implemented)
├── tasks.py               # 🚧 Background tasks (to be implemented)
├── utils.py               # 🚧 Utility functions (to be implemented)
├── migrations/            # Database migrations
├── management/commands/   # Custom Django commands
└── tests/                 # Unit tests
```

### 🚧 **conversations/** - Chat Management (STRUCTURE READY)
```
conversations/
├── __init__.py
├── apps.py                # Django app configuration
├── models.py              # 🚧 Conversation, Message models (to be implemented)
├── serializers.py         # 🚧 Chat serializers (to be implemented)
├── views.py               # 🚧 Chat APIs (to be implemented)
├── urls.py                # 🚧 Chat endpoints (to be implemented)
├── admin.py               # 🚧 Admin interface (to be implemented)
├── permissions.py         # 🚧 Chat permissions (to be implemented)
├── tasks.py               # 🚧 Background tasks (to be implemented)
├── utils.py               # 🚧 Utility functions (to be implemented)
├── migrations/            # Database migrations
├── management/commands/   # Custom Django commands
└── tests/                 # Unit tests
```

### 🚧 **integrations/** - Third-party APIs (STRUCTURE READY)
```
integrations/
├── __init__.py
├── apps.py                # Django app configuration
├── models.py              # 🚧 Integration models (to be implemented)
├── serializers.py         # 🚧 Integration serializers (to be implemented)
├── views.py               # 🚧 Integration APIs (to be implemented)
├── urls.py                # 🚧 Integration endpoints (to be implemented)
├── admin.py               # 🚧 Admin interface (to be implemented)
├── permissions.py         # 🚧 Integration permissions (to be implemented)
├── tasks.py               # 🚧 Background tasks (to be implemented)
├── utils.py               # 🚧 Utility functions (to be implemented)
├── migrations/            # Database migrations
├── management/commands/   # Custom Django commands
└── tests/                 # Unit tests
```

### 🚧 **analytics/** - Performance Metrics (STRUCTURE READY)
```
analytics/
├── __init__.py
├── apps.py                # Django app configuration
├── models.py              # 🚧 Analytics models (to be implemented)
├── serializers.py         # 🚧 Analytics serializers (to be implemented)
├── views.py               # 🚧 Analytics APIs (to be implemented)
├── urls.py                # 🚧 Analytics endpoints (to be implemented)
├── admin.py               # 🚧 Admin interface (to be implemented)
├── permissions.py         # 🚧 Analytics permissions (to be implemented)
├── tasks.py               # 🚧 Background tasks (to be implemented)
├── utils.py               # 🚧 Utility functions (to be implemented)
├── migrations/            # Database migrations
├── management/commands/   # Custom Django commands
└── tests/                 # Unit tests
```

## ⚙️ Configuration System

### Environment-Specific Settings

1. **base.py** (276 lines) - Core configuration
   - Django apps configuration
   - Database settings
   - JWT authentication
   - DRF configuration
   - Logging configuration
   - Third-party API keys

2. **development.py** - Development environment
   - Debug mode enabled
   - Local database configuration
   - Debug toolbar integration
   - Console email backend
   - Relaxed CORS settings

3. **production.py** - Production environment
   - Security hardening
   - AWS S3 file storage
   - Sentry error monitoring
   - SSL/HTTPS enforcement
   - Performance optimizations

4. **test.py** - Testing environment
   - In-memory SQLite database
   - Disabled migrations
   - Fast password hashing

## 🔧 Code Quality & Linting

### Automated Code Quality Tools

1. **Black** - Code formatting (88 character line length)
2. **isort** - Import sorting with Django-aware configuration
3. **Flake8** - Python linting with Django-specific rules
4. **MyPy** - Static type checking with Django stubs
5. **Bandit** - Security vulnerability scanning
6. **Pre-commit hooks** - Automated checks before commits

### Configuration Files
- `pyproject.toml` - Tool configurations
- `.flake8` - Linting rules
- `.pre-commit-config.yaml` - Git hooks

## 🚀 API Endpoints (Implemented)

### Authentication Endpoints
```
POST /api/v1/auth/register/          # User registration
POST /api/v1/auth/login/             # User login
POST /api/v1/auth/token/refresh/     # JWT token refresh
GET  /api/v1/auth/profile/           # Get user profile
PATCH /api/v1/auth/profile/          # Update user profile
GET  /api/v1/auth/profile/details/   # Get detailed profile
PATCH /api/v1/auth/profile/details/  # Update detailed profile
POST /api/v1/auth/password/change/   # Change password
```

### API Documentation
```
GET /api/schema/                     # OpenAPI schema
GET /api/docs/                       # Swagger UI
GET /api/redoc/                      # ReDoc documentation
```

## 📊 What's Been Accomplished

### ✅ **Completed Components**

1. **Project Foundation**
   - Complete Django project structure
   - Environment-specific settings
   - Comprehensive dependency management
   - Code quality tools and linting setup

2. **User Management System**
   - Custom User model with email authentication
   - User registration and login APIs
   - JWT token-based authentication
   - User profile management with branding
   - Password management
   - Email verification system
   - Django admin integration

3. **Development Infrastructure**
   - Pre-commit hooks for code quality
   - Automated testing setup
   - Logging and monitoring configuration
   - API documentation with Swagger/ReDoc

4. **Security & Performance**
   - Production-ready security settings
   - AWS S3 integration for file storage
   - Redis caching configuration
   - Sentry error monitoring
   - CORS configuration

### 🚧 **Ready for Implementation**

1. **Chatbot Management**
   - App structure created
   - Ready for model implementation
   - API endpoints to be built

2. **Conversation Handling**
   - App structure created
   - Ready for chat models
   - Real-time messaging to be implemented

3. **Third-party Integrations**
   - App structure created
   - HubSpot API integration to be built
   - OpenAI API integration to be implemented
   - Google Calendar integration to be added

4. **Analytics & Reporting**
   - App structure created
   - Metrics models to be implemented
   - Dashboard APIs to be built

## 🎯 Next Steps

1. **Implement Chatbot Models & APIs**
2. **Build Conversation Management System**
3. **Integrate HubSpot API for Lead Syncing**
4. **Add OpenAI Integration for Chat Intelligence**
5. **Implement Analytics and Reporting**
6. **Add Real-time Chat Capabilities**
7. **Build Admin Dashboard**
8. **Add Comprehensive Testing**
9. **Deploy to Production Environment**

## 👥 Team

- **Project Manager**: Mariam Farooqi
- **Technical Lead**: Waleed Amjad
- **Team Lead**: Muhammad Arsalan

---

1. Start Celery Worker (MAC)

```celery -A manta_engage worker -l info```

2. Start Celery Beat (MAC)
```celery -A manta_engage beat -l info```

1. Start Celery Worker (Windows)

```celery -A manta_engage worker --pool=solo -l info```

2. Start Celery Beat (Windows)
```celery -A manta_engage beat -l info```

This documentation provides a comprehensive overview of the current state of the Manta Engage backend. The foundation is solid and ready for the implementation of the remaining features.
