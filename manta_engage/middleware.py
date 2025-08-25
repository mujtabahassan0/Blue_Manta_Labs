import logging
import time
from django.utils.deprecation import MiddlewareMixin
# Add this import for the exception
from django.core.exceptions import RequestDataTooBig


class RequestLoggingMiddleware(MiddlewareMixin):
    """
    Middleware to log detailed request and response information for real-time monitoring.
    """
    
    def __init__(self, get_response=None):
        super().__init__(get_response)
        self.logger = logging.getLogger('django.request')

    def process_request(self, request):
        """Log incoming request details."""
        request._start_time = time.time()
        
        # Extract user info
        user_info = getattr(request.user, 'username', 'Anonymous') if hasattr(request, 'user') else 'Unknown'
        
        # Extract IP address
        ip_address = self.get_client_ip(request)
        
        # Log request with detailed info
        self.logger.info(
            f"🔄 INCOMING: {request.method} {request.get_full_path()} | "
            f"User: {user_info} | IP: {ip_address} | "
            f"Content-Type: {request.META.get('CONTENT_TYPE', 'N/A')}"
        )
        
        # Log request body for POST/PUT/PATCH (but handle large requests gracefully)
        if request.method in ['POST', 'PUT', 'PATCH']:
            content_type = request.META.get('CONTENT_TYPE', '')
            
            # Skip body logging for multipart/form-data (file uploads) to avoid loading large files
            if content_type.startswith('multipart/form-data'):
                self.logger.debug("📝 Request Body: [Multipart/form-data - skipped for performance]")
            else:
                # For other content types, try to log body with error handling
                try:
                    if hasattr(request, 'body'):
                        body = request.body.decode('utf-8')[:500]  # Limit to 500 chars
                        if body:
                            self.logger.debug(f"📝 Request Body: {body}...")
                except RequestDataTooBig:
                    self.logger.debug("📝 Request Body: [Too large - exceeds DATA_UPLOAD_MAX_MEMORY_SIZE]")
                except Exception as e:
                    self.logger.debug(f"📝 Request Body: [Error reading body: {str(e)}]")

    def process_response(self, request, response):
        """Log response details."""
        if hasattr(request, '_start_time'):
            duration = time.time() - request._start_time
            
            # Choose emoji based on status code
            if 200 <= response.status_code < 300:
                status_emoji = "✅"
            elif 300 <= response.status_code < 400:
                status_emoji = "🔄"
            elif 400 <= response.status_code < 500:
                status_emoji = "⚠️"
            else:
                status_emoji = "❌"
            
            self.logger.info(
                f"{status_emoji} RESPONSE: {request.method} {request.get_full_path()} | "
                f"Status: {response.status_code} | Duration: {duration:.3f}s | "
                f"Size: {len(getattr(response, 'content', b''))} bytes"
            )
        
        return response

    def process_exception(self, request, exception):
        """Log exceptions."""
        if hasattr(request, '_start_time'):
            duration = time.time() - request._start_time
            self.logger.error(
                f"💥 EXCEPTION: {request.method} {request.get_full_path()} | "
                f"Error: {str(exception)} | Duration: {duration:.3f}s"
            )

    def get_client_ip(self, request):
        """Extract the real client IP address."""
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0]
        else:
            ip = request.META.get('REMOTE_ADDR', 'Unknown')
        return ip 