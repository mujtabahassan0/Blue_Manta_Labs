import random
import string
import logging
import smtplib

from django.conf import settings
from django.core.mail import EmailMessage

logger = logging.getLogger(__name__)


def organization_logo_upload_path(instance, filename):
    return filename


def generate_otp():
    return ''.join(random.choices(string.digits, k=6))


def send_otp_email(email, otp, organization_name):
    logger.info(f"send_otp_email called with email: {email}, organization: {organization_name}")
    
    subject = "Password Reset OTP - Manta Engage"
    message = f"""Hi {organization_name},

You have requested to reset your password. Please use the following OTP to reset your password:

OTP: {otp}

This OTP is valid for 5 minutes only.

If you did not request this password reset, please ignore this email.

Best regards,
Manta Engage Team

---
This email was sent from Manta Engage platform.
For support, please contact our team."""
    
    logger.info(f"Email content prepared - Subject: {subject}")
    logger.info(f"Attempting to send OTP email to {email} for organization: {organization_name}")
    logger.info(f"Email configuration - From: {settings.EMAIL_HOST_USER}")
    logger.info(f"SMTP Settings - Host: {settings.EMAIL_HOST}, Port: {settings.EMAIL_PORT}, TLS: {settings.EMAIL_USE_TLS}")
    
    if not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD:
        logger.error("Email settings not configured. Please set EMAIL_HOST_USER and EMAIL_HOST_PASSWORD in environment variables.")
        return False
    
    try:
        logger.info(f"Creating EmailMessage object...")
        email_msg = EmailMessage(
            subject=subject,
            body=message,
            from_email=settings.EMAIL_HOST_USER,
            to=[email],
            headers={
                'X-Priority': '1',
                'X-MSMail-Priority': 'High',
                'Importance': 'high',
                'X-Mailer': 'Manta Engage Platform',
                'List-Unsubscribe': f'<mailto:{settings.EMAIL_HOST_USER}?subject=unsubscribe>',
                'X-Report-Abuse': f'Please report abuse here: mailto:{settings.EMAIL_HOST_USER}?subject=abuse',
                'X-Entity-Ref-ID': 'manta-engage-otp',
                'Precedence': 'bulk',
                'Auto-Submitted': 'auto-generated',
            }
        )
        
        logger.info(f"EmailMessage created, attempting to send...")
        email_msg.send(fail_silently=False)
        logger.info(f"Email sent successfully to {email} for organization: {organization_name}")
        return True
        
    except smtplib.SMTPAuthenticationError as e:
        logger.error(f"SMTP Authentication failed: {str(e)}")
        logger.error("This usually means:")
        logger.error("1. Gmail App Password is incorrect")
        logger.error("2. 2FA is not enabled on Gmail account")
        logger.error("3. Less secure app access is disabled")
        return False
        
    except smtplib.SMTPConnectError as e:
        logger.error(f"SMTP Connection failed: {str(e)}")
        logger.error("This usually means:")
        logger.error("1. Network connectivity issues")
        logger.error("2. Firewall blocking SMTP port 587")
        logger.error("3. Gmail SMTP server is down")
        return False
        
    except smtplib.SMTPRecipientsRefused as e:
        logger.error(f"Recipient email rejected: {str(e)}")
        logger.error(f"The email address {email} was rejected by the server")
        return False
        
    except Exception as e:
        logger.error(f"Email sending failed to {email} for organization: {organization_name}")
        logger.error(f"Error details: {str(e)}")
        logger.error(f"Error type: {type(e).__name__}")
        logger.error(f"Email configuration used - From: {settings.EMAIL_HOST_USER}, To: {email}")
        return False 