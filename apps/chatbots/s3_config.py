import os
import boto3
from django.conf import settings
from storages.backends.s3boto3 import S3Boto3Storage
import logging

logger = logging.getLogger(__name__)

class DataSourceS3Storage(S3Boto3Storage):
    location = 'data_sources'
    default_acl = 'private'
    file_overwrite = False
    
    def _save(self, name, content):
        logger.info(f"Saving data source file to S3: {name}")
        logger.info(f"Bucket: {settings.AWS_STORAGE_BUCKET_NAME}")
        return super()._save(name, content)

class ChatbotLogoS3Storage(S3Boto3Storage):
    location = 'chatbot_logos'
    default_acl = 'private'
    file_overwrite = False
    
    def _save(self, name, content):
        logger.info(f"Saving chatbot logo to S3: {name}")
        logger.info(f"Bucket: {settings.AWS_STORAGE_BUCKET_NAME}")
        return super()._save(name, content)

class OrganizationLogoS3Storage(S3Boto3Storage):
    location = 'organization_logos'
    default_acl = 'private'
    file_overwrite = False
    
    def _save(self, name, content):
        logger.info(f"Saving organization logo to S3: {name}")
        logger.info(f"Bucket: {settings.AWS_STORAGE_BUCKET_NAME}")
        return super()._save(name, content)



class ChatbotImageS3Storage(S3Boto3Storage):
    location = 'chatbot_images'
    default_acl = 'private'
    file_overwrite = False
    
    def _save(self, name, content):
        logger.info(f"Saving chatbot image to S3: {name}")
        logger.info(f"Bucket: {settings.AWS_STORAGE_BUCKET_NAME}")
        return super()._save(name, content)