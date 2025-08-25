from django.http import JsonResponse
from django.db import connection
from django.core.cache import cache
from django.conf import settings
import time


def health_check(request):
    health_status = {
        "status": "healthy",
        "timestamp": time.time(),
        "services": {}
    }
    
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            health_status["services"]["database"] = {
                "status": "healthy",
                "response_time": None
            }
    except Exception as e:
        health_status["status"] = "unhealthy"
        health_status["services"]["database"] = {
            "status": "unhealthy",
            "error": str(e)
        }
    
    if hasattr(settings, 'CACHES') and settings.CACHES:
        try:
            cache.set('health_check', 'test', 1)
            cache.get('health_check')
            health_status["services"]["cache"] = {
                "status": "healthy"
            }
        except Exception as e:
            health_status["services"]["cache"] = {
                "status": "unhealthy",
                "error": str(e)
            }
    
    if any(service.get("status") == "unhealthy" for service in health_status["services"].values()):
        health_status["status"] = "unhealthy"
    
    status_code = 200 if health_status["status"] == "healthy" else 503
    
    return JsonResponse(health_status, status=status_code)


def simple_health_check(request):
    return JsonResponse({"status": "OK"})


def detailed_health_check(request):
    import os
    import sys
    
    health_status = {
        "status": "healthy",
        "timestamp": time.time(),
        "application": {
            "name": "Manta Engage",
            "version": getattr(settings, 'APP_VERSION', '1.0.0'),
            "environment": getattr(settings, 'ENVIRONMENT', 'development'),
            "python_version": sys.version,
            "django_version": settings.DJANGO_VERSION if hasattr(settings, 'DJANGO_VERSION') else 'Unknown'
        },
        "services": {}
    }
    
    try:
        start_time = time.time()
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            db_time = time.time() - start_time
            
        health_status["services"]["database"] = {
            "status": "healthy",
            "response_time_ms": round(db_time * 1000, 2),
            "connection_info": {
                "engine": connection.settings_dict.get('ENGINE', 'Unknown'),
                "name": connection.settings_dict.get('NAME', 'Unknown')
            }
        }
    except Exception as e:
        health_status["status"] = "unhealthy"
        health_status["services"]["database"] = {
            "status": "unhealthy",
            "error": str(e)
        }
    
    if hasattr(settings, 'CACHES') and settings.CACHES:
        try:
            start_time = time.time()
            cache.set('health_check', 'test', 1)
            cache.get('health_check')
            cache_time = time.time() - start_time
            
            health_status["services"]["cache"] = {
                "status": "healthy",
                "response_time_ms": round(cache_time * 1000, 2)
            }
        except Exception as e:
            health_status["services"]["cache"] = {
                "status": "unhealthy",
                "error": str(e)
            }
    
    if hasattr(settings, 'STATIC_ROOT') and settings.STATIC_ROOT:
        try:
            import os
            if os.path.exists(settings.STATIC_ROOT):
                health_status["services"]["static_files"] = {
                    "status": "healthy",
                    "path": settings.STATIC_ROOT
                }
            else:
                health_status["services"]["static_files"] = {
                    "status": "warning",
                    "message": "Static root directory does not exist"
                }
        except Exception as e:
            health_status["services"]["static_files"] = {
                "status": "unhealthy",
                "error": str(e)
            }
    
    unhealthy_services = [service for service in health_status["services"].values() 
                         if service.get("status") == "unhealthy"]
    
    if unhealthy_services:
        health_status["status"] = "unhealthy"
    elif any(service.get("status") == "warning" for service in health_status["services"].values()):
        health_status["status"] = "degraded"
    
    if health_status["status"] == "healthy":
        status_code = 200
    elif health_status["status"] == "degraded":
        status_code = 200
    else:
        status_code = 503
    
    return JsonResponse(health_status, status=status_code) 