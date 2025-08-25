import logging
from typing import List, Dict, Any, Optional, Callable
from langchain.text_splitter import RecursiveCharacterTextSplitter
import tiktoken
import re

logger = logging.getLogger(__name__)


class EnhancedTextSplitter:
    def __init__(
        self,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        chunking_method: str = "character",
        token_model: str = "cl100k_base",
        length_function: Callable = len,
        separators: List[str] = None
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.chunking_method = chunking_method.lower()
        self.token_model = token_model
        
        if separators is None:
            separators = ["\n\n", "\n", ".", "!", "?", ",", " ", ""]
        
        self.char_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=length_function,
            separators=separators
        )
        
        self._initialize_splitter()
    
    def _initialize_splitter(self):
        if self.chunking_method == "token":
            self._setup_token_splitter()
        elif self.chunking_method == "sentence":
            self._setup_sentence_splitter()
    
    def _setup_token_splitter(self):
        try:
            self.tokenizer = tiktoken.get_encoding(self.token_model)
            self.token_splitter = RecursiveCharacterTextSplitter(
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap,
                length_function=self._token_length,
                separators=self.char_splitter.separators
            )
        except Exception as e:
            logger.warning(f"Failed to initialize token-based splitter: {e}. Falling back to character-based.")
            self.chunking_method = "character"
    
    def _setup_sentence_splitter(self):
        self.sentence_pattern = re.compile(r'(?<=[.!?])\s+')
    
    def _token_length(self, text: str) -> int:
        try:
            return len(self.tokenizer.encode(text))
        except Exception as e:
            logger.warning(f"Error calculating token length: {e}. Using character length.")
            return len(text)
    
    def _split_by_sentences(self, text: str) -> List[str]:
        sentences = self.sentence_pattern.split(text.strip())
        if not sentences:
            return [text]
        
        chunks = []
        current_chunk = ""
        current_sentence_count = 0
        
        for sentence in sentences:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            if current_sentence_count >= self.chunk_size and current_chunk:
                chunks.append(current_chunk.strip())
                
                if self.chunk_overlap > 0 and current_sentence_count >= self.chunk_overlap:
                    overlap_sentences = current_chunk.split('. ')[-self.chunk_overlap:]
                    current_chunk = '. '.join(overlap_sentences) + '. ' + sentence
                    current_sentence_count = len(overlap_sentences) + 1
                else:
                    current_chunk = sentence
                    current_sentence_count = 1
            else:
                if current_chunk:
                    current_chunk += " " + sentence
                else:
                    current_chunk = sentence
                current_sentence_count += 1
        
        if current_chunk.strip():
            chunks.append(current_chunk.strip())
        
        return chunks if chunks else [text]
    
    def split_text(self, text: str) -> List[str]:
        try:
            if self.chunking_method == "token" and hasattr(self, 'token_splitter'):
                chunks = self.token_splitter.split_text(text)
                logger.debug(f"Split text into {len(chunks)} token-based chunks")
            elif self.chunking_method == "sentence":
                chunks = self._split_by_sentences(text)
                logger.debug(f"Split text into {len(chunks)} sentence-based chunks")
            else:
                chunks = self.char_splitter.split_text(text)
                logger.debug(f"Split text into {len(chunks)} character-based chunks")
            
            return chunks
        except Exception as e:
            logger.error(f"Error splitting text: {str(e)}")
            raise
    
    def get_chunk_info(self, chunks: List[str]) -> Dict[str, Any]:
        if not chunks:
            return {
                "count": 0,
                "total_length": 0,
                "avg_length": 0,
                "method": "none"
            }
        
        if self.chunking_method == "token" and hasattr(self, 'tokenizer'):
            lengths = [self._token_length(chunk) for chunk in chunks]
            method = f"token-based ({self.token_model})"
        elif self.chunking_method == "sentence":
            lengths = [len(self.sentence_pattern.split(chunk)) for chunk in chunks]
            method = "sentence-based"
        else:
            lengths = [len(chunk) for chunk in chunks]
            method = "character-based"
        
        return {
            "count": len(chunks),
            "total_length": sum(lengths),
            "avg_length": sum(lengths) // len(lengths),
            "max_length": max(lengths),
            "min_length": min(lengths),
            "method": method
        }


class TextSplitterFactory:
    @classmethod
    def create_default_splitter(cls) -> EnhancedTextSplitter:
        return EnhancedTextSplitter(chunking_method="character")
    
    @classmethod
    def create_token_splitter(
        cls,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        token_model: str = "cl100k_base"
    ) -> EnhancedTextSplitter:
        return EnhancedTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            chunking_method="token",
            token_model=token_model
        )
    
    @classmethod
    def create_sentence_splitter(
        cls,
        chunk_size: int = 10,
        chunk_overlap: int = 2
    ) -> EnhancedTextSplitter:
        return EnhancedTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            chunking_method="sentence"
        )
    
    @classmethod
    def create_custom_splitter(
        cls,
        chunk_size: int = 1000,
        chunk_overlap: int = 200,
        chunking_method: str = "character",
        **kwargs
    ) -> EnhancedTextSplitter:
        return EnhancedTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            chunking_method=chunking_method,
            **kwargs
        ) 