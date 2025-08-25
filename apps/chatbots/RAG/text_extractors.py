import logging
from abc import ABC, abstractmethod
from typing import Any, Dict
import PyPDF2
import docx2txt
import pandas as pd
logger = logging.getLogger(__name__)


class BaseTextExtractor(ABC):
    @abstractmethod
    def extract(self, file_path: str) -> str:
        pass


class PDFExtractor(BaseTextExtractor):
    def extract(self, file_path: str) -> str:
        try:
            text = ""
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                for page in pdf_reader.pages:
                    text += page.extract_text() + "\n"
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {str(e)}")
            raise


class DOCXExtractor(BaseTextExtractor):
    def extract(self, file_path: str) -> str:
        try:
            text = docx2txt.process(file_path)
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting text from DOCX: {str(e)}")
            raise


class TXTExtractor(BaseTextExtractor):
    def extract(self, file_path: str) -> str:
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                text = file.read()
            return text.strip()
        except Exception as e:
            logger.error(f"Error extracting text from TXT: {str(e)}")
            raise


class BaseDataFrameExtractor(BaseTextExtractor):
    def _dataframe_to_text(self, df: pd.DataFrame) -> str:
        text_lines = []
        text_lines.append("Column headers: " + ", ".join(df.columns.tolist()))
        text_lines.append(f"Total rows: {len(df)}")
        text_lines.append("Data:")
        for index, row in df.iterrows():
            row_text = ", ".join([f"{col}: {val}" for col, val in row.items()])
            text_lines.append(f"Row {index + 1}: {row_text}")
        return "\n".join(text_lines)


class CSVExtractor(BaseDataFrameExtractor):
    def extract(self, file_path: str) -> str:
        try:
            df = pd.read_csv(file_path)
            return self._dataframe_to_text(df)
        except Exception as e:
            logger.error(f"Error extracting text from CSV: {str(e)}")
            raise


class XLSXExtractor(BaseDataFrameExtractor):
    def extract(self, file_path: str) -> str:
        try:
            df = pd.read_excel(file_path, engine='openpyxl')
            return self._dataframe_to_text(df)
        except Exception as e:
            logger.error(f"Error extracting text from XLSX: {str(e)}")
            raise


class XLSExtractor(BaseDataFrameExtractor):
    def extract(self, file_path: str) -> str:
        try:
            df = pd.read_excel(file_path, engine='xlrd')
            return self._dataframe_to_text(df)
        except Exception as e:
            logger.error(f"Error extracting text from XLS: {str(e)}")
            raise


class TextExtractorFactory:
    _extractors = {
        'pdf': PDFExtractor,
        'docx': DOCXExtractor,
        'txt': TXTExtractor,
        'csv': CSVExtractor,
        'xlsx': XLSXExtractor,
        'xls': XLSExtractor,
    }
    
    @classmethod
    def get_extractor(cls, file_type: str) -> BaseTextExtractor:
        file_type_lower = file_type.lower()
        if file_type_lower not in cls._extractors:
            raise ValueError(f"Unsupported file type: {file_type}")
        extractor_class = cls._extractors[file_type_lower]
        return extractor_class()
    
    @classmethod
    def extract_text(cls, file_path: str, file_type: str) -> str:
        extractor = cls.get_extractor(file_type)
        return extractor.extract(file_path)
    
    @classmethod
    def get_supported_types(cls) -> list:
        return list(cls._extractors.keys()) 