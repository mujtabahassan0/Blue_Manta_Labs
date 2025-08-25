from django.db import models
from django.utils.translation import gettext_lazy as _
from .chatbot import Chatbot
from ..s3_config import DataSourceS3Storage
from ..services import datasource_upload_path


class DataSource_Type_Choices(models.TextChoices):
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    CSV = "csv"
    XLSX = "xlsx"
    XLS = "xls"


class DataSource(models.Model):
    chatbot_id=models.ForeignKey(Chatbot, on_delete=models.CASCADE)
    source_type=models.CharField(max_length=255, choices=DataSource_Type_Choices.choices)
    content=models.TextField()
    file=models.FileField(storage=DataSourceS3Storage(), upload_to=datasource_upload_path, null=True, blank=True)
    file_name=models.CharField(max_length=255, null=True, blank=True)
    last_synced_at=models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("DataSource")
        verbose_name_plural = _("DataSources")
        db_table = "data_sources"
    
    def __str__(self):
        return f"{self.source_type} - {self.chatbot_id.name}"
    
    def clean(self):
        from django.core.exceptions import ValidationError
        
        if self.source_type in ['pdf', 'docx', 'txt', 'csv', 'xlsx', 'xls']:
            if not self.file:
                raise ValidationError(f"File upload is required for {self.source_type} source type")
            if self.content:
                raise ValidationError(f"Content should not be provided for {self.source_type} source type")
    
    def delete_file_from_s3(self):
        if self.file:
            try:
                self.file.delete(save=False)
                return True
            except Exception as e:
                import logging
                logger = logging.getLogger(__name__)
                logger.error(f"Error deleting S3 file for datasource {self.id}: {str(e)}")
                return False
        return False
    
    def delete(self, *args, **kwargs):
        if self.file:
            self.file.delete(save=False)
        
        if self.source_type in ['pdf', 'docx', 'txt', 'csv', 'xlsx', 'xls']:
            try:
                from ..utils import document_processor
                collection_name = document_processor.create_collection_name(self.chatbot_id.id)
                document_processor.delete_datasource_embeddings(collection_name, self.id)
            except Exception as e:
                import logging
                logger = logging.getLogger(__name__)
                logger.error(f"Error deleting embeddings during model deletion for datasource {self.id}: {str(e)}")
        
        super().delete(*args, **kwargs) 