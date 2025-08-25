import os
import uuid
import re
from typing import List, Dict, Any
from sentence_transformers import SentenceTransformer
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct, Filter, FieldCondition, MatchValue
from dotenv import load_dotenv
import logging
from django.utils import timezone
import openai
from langdetect import detect

from .RAG.text_extractors import TextExtractorFactory
from .RAG.enhanced_splitters import TextSplitterFactory

load_dotenv()
logger = logging.getLogger(__name__)

class DocumentProcessor:
    
    def __init__(self):
        self.embedding_model = SentenceTransformer('all-MiniLM-L6-v2')
        self.text_splitter = TextSplitterFactory.create_default_splitter()
        self.qdrant_client = QdrantClient(url=os.getenv('QDRANT_URL', 'http://localhost:6333'))
    
    def detect_language(self, text: str) -> str:
        try:
            detected_lang = detect(text)
            if detected_lang in ['es', 'spanish']:
                return 'spanish'
            elif detected_lang in ['en', 'english']:
                return 'english'
            else:
                return 'english'
        except:
            return 'english'
    
    def translate_text_to_spanish(self, text: str) -> str:
        try:
            openai_api_key = os.getenv('OPENAI_API_KEY')
            if not openai_api_key:
                logger.error("OpenAI API key not found for translation")
                return text
            
            openai.api_key = openai_api_key
            
            max_chunk_size = 3000  
            if len(text) <= max_chunk_size:
                response = openai.chat.completions.create(
                    model="gpt-3.5-turbo",
                    messages=[{
                        "role": "user", 
                        "content": f"Translate the following English text to Spanish. Maintain the original formatting and structure:\n\n{text}"
                    }],
                    max_tokens=4000,
                    temperature=0
                )
                return response.choices[0].message.content
            else:
                chunks = [text[i:i+max_chunk_size] for i in range(0, len(text), max_chunk_size)]
                translated_chunks = []
                
                for chunk in chunks:
                    response = openai.chat.completions.create(
                        model="gpt-3.5-turbo",
                        messages=[{
                            "role": "user", 
                            "content": f"Translate the following English text to Spanish. Maintain the original formatting and structure:\n\n{chunk}"
                        }],
                        max_tokens=4000,
                        temperature=0
                    )
                    translated_chunks.append(response.choices[0].message.content)
                
                return "\n".join(translated_chunks)
                
        except Exception as e:
            logger.error(f"Error translating text to Spanish: {str(e)}")
            return text
    
    def extract_text_from_file(self, file_path: str, file_type: str) -> str:
        try:
            return TextExtractorFactory.extract_text(file_path, file_type)
        except Exception as e:
            logger.error(f"Error extracting text from {file_type} file: {str(e)}")
            raise
    
    def chunk_text(self, text: str) -> List[str]:
        try:
            chunks = self.text_splitter.split_text(text)
            return chunks
        except Exception as e:
            logger.error(f"Error chunking text: {str(e)}")
            raise
    
    def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        try:
            embeddings = self.embedding_model.encode(texts)
            return embeddings.tolist()
        except Exception as e:
            logger.error(f"Error generating embeddings: {str(e)}")
            raise
    
    def create_collection_name(self, chatbot_id: int) -> str:
        return f"chatbot_{chatbot_id}"
    
    def ensure_collection_exists(self, collection_name: str):
        try:
            collections = self.qdrant_client.get_collections()
            collection_names = [col.name for col in collections.collections]
            if collection_name not in collection_names:
                self.qdrant_client.create_collection(
                    collection_name=collection_name,
                    vectors_config=VectorParams(
                        size=384,
                        distance=Distance.COSINE
                    )
                )
                logger.info(f"Created collection: {collection_name}")
        except Exception as e:
            logger.error(f"Error ensuring collection exists: {str(e)}")
            raise
    
    def store_embeddings(self, collection_name: str, chunks: List[str], embeddings: List[List[float]], metadata: Dict[str, Any]) -> List[str]:
        try:
            self.ensure_collection_exists(collection_name)
            
            if not chunks or not embeddings:
                logger.warning(f"No chunks or embeddings provided for collection {collection_name}")
                return []
            
            if len(chunks) != len(embeddings):
                logger.error(f"Mismatch between chunks ({len(chunks)}) and embeddings ({len(embeddings)})")
                return []
            
            points = []
            point_ids = []
            
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                if not chunk or not embedding:
                    logger.warning(f"Skipping empty chunk or embedding at index {i}")
                    continue
                    
                point_id = str(uuid.uuid4())
                point_ids.append(point_id)
                
                payload = {
                    "text": chunk,
                    "chunk_index": i,
                    "datasource_id": metadata.get("datasource_id"),
                    "chatbot_id": metadata.get("chatbot_id"),
                    "source_type": metadata.get("source_type", "document"),
                    "created_at": metadata.get("created_at"),
                    "language": metadata.get("language", "english"),
                    "visitor_id": metadata.get("visitor_id")
                }
                
                logger.info(f"Storing chunk {i+1}/{len(chunks)}: {chunk[:80]}... | source_type: {payload['source_type']} | datasource_id: {payload['datasource_id']} | language: {payload['language']}")
                
                point = PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload=payload
                )
                points.append(point)
            
            if not points:
                logger.warning(f"No valid points to store in collection {collection_name}")
                return []
            
            batch_size = 100
            stored_point_ids = []
            
            for i in range(0, len(points), batch_size):
                batch = points[i:i + batch_size]
                try:
                    self.qdrant_client.upsert(
                        collection_name=collection_name,
                        points=batch
                    )
                    stored_point_ids.extend([p.id for p in batch])
                    logger.info(f"Stored batch {i//batch_size + 1}/{(len(points) + batch_size - 1)//batch_size} in collection {collection_name}")
                except Exception as e:
                    logger.error(f"Error storing batch {i//batch_size + 1}: {str(e)}")
            
            logger.info(f"Successfully stored {len(stored_point_ids)} embeddings in collection: {collection_name} for language: {metadata.get('language', 'english')}")
            return stored_point_ids
                
        except Exception as e:
            logger.error(f"Error storing embeddings: {str(e)}")
            import traceback
            logger.error(f"Full traceback: {traceback.format_exc()}")
            raise

    def search_similar_chunks(self, collection_name: str, query_text: str, limit: int = 20, chatbot_id: int = None) -> List[Dict[str, Any]]:
        try:
            collections = self.qdrant_client.get_collections()
            collection_names = [col.name for col in collections.collections]
            if collection_name not in collection_names:
                logger.warning(f"Collection {collection_name} does not exist - no embeddings available")
                return []
            
            valid_datasource_ids = set()
            if chatbot_id:
                from .models import DataSource
                datasources = DataSource.objects.filter(chatbot_id=chatbot_id)
                valid_datasource_ids = set(datasources.values_list('id', flat=True))
                logger.info(f"Valid datasource IDs for chatbot {chatbot_id}: {valid_datasource_ids}")

            
            query_language = self.detect_language(query_text)
            logger.info(f"Searching for chunks in language: {query_language}")
            
            query_embedding = self.embedding_model.encode([query_text])[0].tolist()
            
            try:
                language_filter = Filter(
                    must=[
                        FieldCondition(
                            key="language",
                            match=MatchValue(value=query_language)
                        )
                    ]
                )
                
                search_result = self.qdrant_client.search(
                    collection_name=collection_name,
                    query_vector=query_embedding,
                    query_filter=language_filter,
                    limit=limit * 2,
                    score_threshold=0.1
                )
                
                document_chunks = []
                text_prompt_chunks = []
                
                for scored_point in search_result:
                    payload = scored_point.payload
                    source_type = payload.get("source_type", "unknown")
                    datasource_id = payload.get("datasource_id")
                    
                    
                    chunk_data = {
                        "text": payload["text"],
                        "score": scored_point.score,
                        "chunk_index": payload.get("chunk_index", 0),
                        "datasource_id": payload.get("datasource_id"),
                        "language": payload.get("language", "english"),
                        "source_type": payload.get("source_type", "unknown"),
                    }
                    
                    if source_type == "text_prompt":
                        text_prompt_chunks.append(chunk_data)
                        logger.info(f"Found TEXT_PROMPT chunk: {payload.get('text', '')[:80]}... | score: {scored_point.score:.3f}")
                    elif source_type == "document" and datasource_id and int(datasource_id) in valid_datasource_ids:
                        document_chunks.append(chunk_data)
                        logger.info(f"Found VALID DOCUMENT chunk: {payload.get('text', '')[:80]}... | datasource_id: {datasource_id} | score: {scored_point.score:.3f}")
                    elif source_type == "document":
                        logger.info(f"SKIPPED INVALID DOCUMENT chunk: {payload.get('text', '')[:80]}... | datasource_id: {datasource_id} | not in valid IDs: {valid_datasource_ids}")
                    elif source_type in ["pdf", "docx", "txt", "csv", "xlsx", "xls"]:
                        if datasource_id and int(datasource_id) in valid_datasource_ids:
                            document_chunks.append(chunk_data)
                            logger.info(f"Found VALID {source_type.upper()} chunk: {payload.get('text', '')[:80]}... | datasource_id: {datasource_id} | score: {scored_point.score:.3f}")
                        else:
                            logger.info(f"SKIPPED INVALID {source_type.upper()} chunk: {payload.get('text', '')[:80]}... | datasource_id: {datasource_id} | not in valid IDs: {valid_datasource_ids}")
                
                all_chunks = text_prompt_chunks + document_chunks
                all_chunks.sort(key=lambda x: x['score'], reverse=True)
                
                results = []
                text_prompt_count = 0
                document_count = 0
                
                for chunk in all_chunks:
                    if len(results) >= limit:
                        break
                    
                    chunk_type = chunk['source_type']
                    
                    max_text_prompt = int(limit * 0.6)
                    
                    if chunk_type == 'text_prompt' and text_prompt_count < max_text_prompt:
                        results.append(chunk)
                        text_prompt_count += 1
                    elif chunk_type in ['document', 'pdf', 'docx', 'txt', 'csv', 'xlsx', 'xls']:
                        results.append(chunk) 
                        document_count += 1
                    elif chunk_type in ['document', 'pdf', 'docx', 'txt', 'csv', 'xlsx', 'xls'] and text_prompt_count >= max_text_prompt:
                        results.append(chunk)
                        document_count += 1
                
                if results:
                    logger.info(f"Found {len(results)} data source chunks: {text_prompt_count} text_prompt, {document_count} valid_document")
                    return results
                else:
                    logger.warning("No text_prompt or valid document chunks found - only conversation/invalid chunks available")
                    return []
                    
            except Exception as e:
                logger.warning(f"Language-specific search failed: {str(e)}")
            
            try:
                logger.info("Trying search without language filter as fallback")
                search_result = self.qdrant_client.search(
                    collection_name=collection_name,
                    query_vector=query_embedding,
                    limit=limit * 2,
                    score_threshold=0.1
                )
                
                document_chunks = []
                text_prompt_chunks = []
                
                for scored_point in search_result:
                    payload = scored_point.payload
                    source_type = payload.get("source_type", "unknown")
                    datasource_id = payload.get("datasource_id")
                    
                    
                    chunk_data = {
                        "text": payload["text"],
                        "score": scored_point.score,
                        "chunk_index": payload.get("chunk_index", 0),
                        "datasource_id": payload.get("datasource_id"),
                        "language": payload.get("language", "english"),
                        "source_type": payload.get("source_type", "unknown"),
                    }
                    
                    if source_type == "text_prompt":
                        text_prompt_chunks.append(chunk_data)
                        logger.info(f"Found TEXT_PROMPT chunk (no filter): {payload.get('text', '')[:80]}... | score: {scored_point.score:.3f}")
                    elif source_type == "document" and datasource_id and int(datasource_id) in valid_datasource_ids:
                        document_chunks.append(chunk_data)
                        logger.info(f"Found VALID DOCUMENT chunk (no filter): {payload.get('text', '')[:80]}... | datasource_id: {datasource_id} | score: {scored_point.score:.3f}")
                    elif source_type == "document":
                        logger.info(f"SKIPPED INVALID DOCUMENT chunk (no filter): {payload.get('text', '')[:80]}... | datasource_id: {datasource_id} | not in valid IDs: {valid_datasource_ids}")
                    elif source_type in ["pdf", "docx", "txt", "csv", "xlsx", "xls"]:
                        if datasource_id and int(datasource_id) in valid_datasource_ids:
                            document_chunks.append(chunk_data)
                            logger.info(f"Found VALID {source_type.upper()} chunk (no filter): {payload.get('text', '')[:80]}... | datasource_id: {datasource_id} | score: {scored_point.score:.3f}")
                        else:
                            logger.info(f"SKIPPED INVALID {source_type.upper()} chunk (no filter): {payload.get('text', '')[:80]}... | datasource_id: {datasource_id} | not in valid IDs: {valid_datasource_ids}")
                
                all_chunks = text_prompt_chunks + document_chunks
                all_chunks.sort(key=lambda x: x['score'], reverse=True)
                
                results = []
                text_prompt_count = 0
                document_count = 0
                
                for chunk in all_chunks:
                    if len(results) >= limit:
                        break
                    
                    chunk_type = chunk['source_type']
                    
                    max_text_prompt = int(limit * 0.6)
                    
                    if chunk_type == 'text_prompt' and text_prompt_count < max_text_prompt:
                        results.append(chunk)
                        text_prompt_count += 1
                    elif chunk_type in ['document', 'pdf', 'docx', 'txt', 'csv', 'xlsx', 'xls']:
                        results.append(chunk) 
                        document_count += 1
                    elif chunk_type in ['document', 'pdf', 'docx', 'txt', 'csv', 'xlsx', 'xls'] and text_prompt_count >= max_text_prompt:
                        results.append(chunk)
                        document_count += 1
                
                logger.info(f"Found {len(results)} data source chunks (fallback): {text_prompt_count} text_prompt, {document_count} valid_document")
                return results
                
            except Exception as e:
                logger.error(f"Fallback search also failed: {str(e)}")
                return []
                
        except Exception as e:
            logger.error(f"Error searching similar chunks: {str(e)}")
            import traceback
            logger.error(f"Full traceback: {traceback.format_exc()}")
            return []
    
    def search_conversation_chunks(self, collection_name: str, query_text: str, limit: int = 3) -> List[Dict[str, Any]]:
        try:
            collections = self.qdrant_client.get_collections()
            collection_names = [col.name for col in collections.collections]
            if collection_name not in collection_names:
                logger.warning(f"Collection {collection_name} does not exist")
                return []
            
            query_language = self.detect_language(query_text)
            
            query_embedding = self.embedding_model.encode([query_text])[0].tolist()
            
            filter_condition = Filter(
                must=[
                    FieldCondition(
                        key="source_type",
                        match=MatchValue(value="conversation")
                    ),
                    FieldCondition(
                        key="language",
                        match=MatchValue(value=query_language)
                    )
                ]
            )
            
            search_result = self.qdrant_client.search(
                collection_name=collection_name,
                query_vector=query_embedding,
                query_filter=filter_condition,
                limit=limit,
                score_threshold=0.5
            )
            
            results = []
            for scored_point in search_result:
                results.append({
                    "text": scored_point.payload["text"],
                    "score": scored_point.score,
                    "chunk_index": 0,
                    "datasource_id": None,
                    "language": scored_point.payload.get("language", "english")
                })
            
            logger.info(f"Found {len(results)} conversation chunks for query in collection: {collection_name}")
            return results
        except Exception as e:
            logger.error(f"Error searching conversation chunks: {str(e)}")
            return []
    
    def delete_datasource_embeddings(self, collection_name: str, datasource_id: int) -> Dict[str, Any]:
        try:
            collections = self.qdrant_client.get_collections()
            collection_names = [col.name for col in collections.collections]
            if collection_name not in collection_names:
                logger.warning(f"Collection {collection_name} does not exist")
                return {"success": False, "message": f"Collection {collection_name} does not exist", "deleted_count": 0}
            
            filter_condition = Filter(
                must=[
                    FieldCondition(
                        key="datasource_id",
                        match=MatchValue(value=datasource_id)
                    )
                ]
            )
            
            count_result = self.qdrant_client.count(
                collection_name=collection_name,
                count_filter=filter_condition
            )
            embeddings_count = count_result.count
            
            self.qdrant_client.delete(
                collection_name=collection_name,
                points_selector=filter_condition
            )
            
            logger.info(f"Deleted {embeddings_count} embeddings for datasource {datasource_id} from collection: {collection_name}")
            return {
                "success": True,
                "message": f"Successfully deleted {embeddings_count} embeddings",
                "deleted_count": embeddings_count
            }
        except Exception as e:
            logger.error(f"Error deleting datasource embeddings: {str(e)}")
            return {
                "success": False,
                "message": f"Error deleting embeddings: {str(e)}",
                "deleted_count": 0
            }
    
    def delete_text_prompt_embeddings(self, collection_name: str, chatbot_id: int) -> Dict[str, Any]:
        try:
            collections = self.qdrant_client.get_collections()
            collection_names = [col.name for col in collections.collections]
            if collection_name not in collection_names:
                logger.warning(f"Collection {collection_name} does not exist")
                return {"success": False, "message": f"Collection {collection_name} does not exist", "deleted_count": 0}
            
            filter_condition = Filter(
                must=[
                    FieldCondition(
                        key="source_type",
                        match=MatchValue(value="text_prompt")
                    ),
                    FieldCondition(
                        key="chatbot_id",
                        match=MatchValue(value=chatbot_id)
                    )
                ]
            )
            
            count_result = self.qdrant_client.count(
                collection_name=collection_name,
                count_filter=filter_condition
            )
            embeddings_count = count_result.count
            
            self.qdrant_client.delete(
                collection_name=collection_name,
                points_selector=filter_condition
            )
            
            logger.info(f"Deleted {embeddings_count} text_prompt embeddings for chatbot {chatbot_id} from collection: {collection_name}")
            return {
                "success": True,
                "message": f"Successfully deleted {embeddings_count} text_prompt embeddings",
                "deleted_count": embeddings_count
            }
        except Exception as e:
            logger.error(f"Error deleting text_prompt embeddings: {str(e)}")
            return {
                "success": False,
                "message": f"Error deleting text_prompt embeddings: {str(e)}",
                "deleted_count": 0
            }
    
    def process_text_prompt(self, text_prompt, chatbot_id: int) -> Dict[str, Any]:
        try:
            print("[DEBUG CHATBOT] Processing embeddings")
            if not text_prompt:
                return {
                    "success": False,
                    "message": "Text prompt is empty or invalid"
                }
            
            collection_name = self.create_collection_name(chatbot_id)
            total_chunks = 0
            total_embeddings = 0
            processed_languages = []
            
            if isinstance(text_prompt, dict):
                text_prompts = text_prompt
            elif isinstance(text_prompt, str) and text_prompt.strip():
                text_prompts = {'tp_eng': text_prompt.strip()}
            else:
                return {
                    "success": False,
                    "message": "Text prompt format is invalid"
                }
            
            english_text = text_prompts.get('tp_eng')
            if english_text and english_text.strip():
                english_chunks = self.chunk_text(english_text)
                if english_chunks:
                    english_embeddings = self.generate_embeddings(english_chunks)
                    
                    english_metadata = {
                        "datasource_id": None,
                        "chatbot_id": chatbot_id,
                        "source_type": "text_prompt",
                        "language": "english",
                        "created_at": str(timezone.now())
                    }
                    
                    english_point_ids = self.store_embeddings(collection_name, english_chunks, english_embeddings, english_metadata)
                    total_chunks += len(english_chunks)
                    total_embeddings += len(english_point_ids)
                    processed_languages.append("english")
                    logger.info(f"Processed English text prompt: {len(english_chunks)} chunks")
            
            spanish_text = text_prompts.get('tp_es')
            if spanish_text and spanish_text.strip():
                spanish_chunks = self.chunk_text(spanish_text)
                if spanish_chunks:
                    spanish_embeddings = self.generate_embeddings(spanish_chunks)
                    
                    spanish_metadata = {
                        "datasource_id": None,
                        "chatbot_id": chatbot_id,
                        "source_type": "text_prompt",
                        "language": "spanish",
                        "created_at": str(timezone.now())
                    }
                    
                    spanish_point_ids = self.store_embeddings(collection_name, spanish_chunks, spanish_embeddings, spanish_metadata)
                    total_chunks += len(spanish_chunks)
                    total_embeddings += len(spanish_point_ids)
                    processed_languages.append("spanish")
                    logger.info(f"Processed Spanish text prompt: {len(spanish_chunks)} chunks")
            
            if not processed_languages:
                return {
                    "success": False,
                    "message": "No valid text prompts found to process"
                }
            
            languages_str = " and ".join(processed_languages)
            print("[DEBUG CHATBOT] Embeddings processed")
            return {
                "success": True,
                "message": f"Processed text prompt in {languages_str}: {total_chunks} total chunks, {total_embeddings} total embeddings",
                "chunks_count": total_chunks,
                "embeddings_count": total_embeddings,
                "processed_languages": processed_languages,
                "collection_name": collection_name
            }
        except Exception as e:
            logger.error(f"Error processing text_prompt: {str(e)}")
            return {
                "success": False,
                "message": f"Error processing text_prompt: {str(e)}"
            }
    
    def process_document(self, file_path: str, file_type: str, chatbot_id: int, datasource_id: int = None) -> Dict[str, Any]:
        try:
            text = self.extract_text_from_file(file_path, file_type)
            if not text.strip():
                raise ValueError("No text extracted from file")
            
            collection_name = self.create_collection_name(chatbot_id)
            total_chunks = 0
            total_embeddings = 0
            
            english_chunks = self.chunk_text(text)
            if english_chunks:
                english_embeddings = self.generate_embeddings(english_chunks)
                
                english_metadata = {
                    "datasource_id": datasource_id,
                    "chatbot_id": chatbot_id,
                    "source_type": file_type,
                    "language": "english",
                    "created_at": str(timezone.now())
                }
                
                english_point_ids = self.store_embeddings(collection_name, english_chunks, english_embeddings, english_metadata)
                total_chunks += len(english_chunks)
                total_embeddings += len(english_point_ids)
                logger.info(f"Processed English document: {len(english_chunks)} chunks")
            
            try:
                logger.info(f"Starting Spanish translation for document")
                spanish_text = self.translate_text_to_spanish(text)
                spanish_chunks = self.chunk_text(spanish_text)
                
                if spanish_chunks:
                    spanish_embeddings = self.generate_embeddings(spanish_chunks)
                    
                    spanish_metadata = {
                        "datasource_id": datasource_id,
                        "chatbot_id": chatbot_id,
                        "source_type": file_type,
                        "language": "spanish",
                        "created_at": str(timezone.now())
                    }
                    
                    spanish_point_ids = self.store_embeddings(collection_name, spanish_chunks, spanish_embeddings, spanish_metadata)
                    total_chunks += len(spanish_chunks)
                    total_embeddings += len(spanish_point_ids)
                    logger.info(f"Processed Spanish document: {len(spanish_chunks)} chunks")
            
            except Exception as e:
                logger.error(f"Error processing Spanish version of document: {str(e)}")
            
            return {
                "success": True,
                "message": f"Processed document in both languages: {total_chunks} total chunks, {total_embeddings} total embeddings",
                "chunks_count": total_chunks,
                "embeddings_count": total_embeddings,
                "collection_name": collection_name
            }
        except Exception as e:
            logger.error(f"Error processing document: {str(e)}")
            return {
                "success": False,
                "message": f"Error processing document: {str(e)}"
            }

    def store_user_message_if_new(self, user_id: str, message: str) -> bool:
        try:
            message_language = self.detect_language(message)
            
            embedding = self.embedding_model.encode([message])[0].tolist()
            collection_name = f"user_info_{user_id}"
            self.ensure_collection_exists(collection_name)
            
            language_filter = Filter(
                must=[
                    FieldCondition(
                        key="language",
                        match=MatchValue(value=message_language)
                    )
                ]
            )
            
            results = self.qdrant_client.search(
                collection_name=collection_name,
                query_vector=embedding,
                query_filter=language_filter,
                limit=1,
                score_threshold=0.8
            )
            if results:
                return False
            
            point_id = str(uuid.uuid4())
            self.qdrant_client.upsert(
                collection_name=collection_name,
                points=[PointStruct(
                    id=point_id,
                    vector=embedding,
                    payload={
                        "user_id": user_id, 
                        "text": message, 
                        "type": "user_message",
                        "language": message_language
                    }
                )]
            )
            return True
        except Exception as e:
            logger.error(f"Error storing user message: {str(e)}")
            return False

    def search_similar_user_messages(self, user_id: str, query_text: str, limit: int = 3, threshold: float = 0.7):
        collection_name = f"user_info_{user_id}"
        try:
            collections = self.qdrant_client.get_collections()
            collection_names = [col.name for col in collections.collections]
            if collection_name not in collection_names:
                logger.info(f"User collection {collection_name} does not exist - user has no previous messages")
                return []
            
            query_language = self.detect_language(query_text)
            logger.info(f"Searching user messages in language: {query_language}")
            
            query_embedding = self.embedding_model.encode([query_text])[0].tolist()
            
            try:
                language_filter = Filter(
                    must=[
                        FieldCondition(
                            key="language",
                            match=MatchValue(value=query_language)
                        )
                    ]
                )
                
                search_result = self.qdrant_client.search(
                    collection_name=collection_name,
                    query_vector=query_embedding,
                    query_filter=language_filter,
                    limit=limit,
                    score_threshold=threshold
                )
                
                results = [p.payload['text'] for p in search_result if 'text' in p.payload]
                if results:
                    logger.info(f"Found {len(results)} user messages in {query_language}")
                    return results
                    
            except Exception as e:
                logger.warning(f"Language-specific user search failed: {str(e)}")
            
            try:
                logger.info("Trying user search without language filter as fallback")
                search_result = self.qdrant_client.search(
                    collection_name=collection_name,
                    query_vector=query_embedding,
                    limit=limit,
                    score_threshold=threshold
                )
                
                results = [p.payload['text'] for p in search_result if 'text' in p.payload]
                logger.info(f"Found {len(results)} user messages (fallback search)")
                return results
                
            except Exception as e:
                logger.error(f"Fallback user search also failed: {str(e)}")
                return []
                
        except Exception as e:
            logger.error(f"Error searching user messages: {str(e)}")
            return []

    def update_datasource_id(self, collection_name: str, datasource_id: int):
        try:
            all_points = self.qdrant_client.scroll(
                collection_name=collection_name,
                limit=10000,
                with_payload=True
            )
            
            points_to_update = []
            for point in all_points[0]:
                if point.payload.get('datasource_id') is None:
                    points_to_update.append(point.id)
            
            if points_to_update:
                self.qdrant_client.set_payload(
                    collection_name=collection_name,
                    payload={'datasource_id': datasource_id},
                    points=points_to_update
                )
                logger.info(f"Updated datasource_id for {len(points_to_update)} points in collection {collection_name}")
            
        except Exception as e:
            logger.error(f"Error updating datasource_id: {str(e)}")

document_processor = DocumentProcessor()

def detect_conversation_status(messages: List[str]) -> str:
    if not messages:
        return "general_inquiry"
    
    combined_text = " ".join(messages).lower()
    
    appointment_keywords = [
        r'appointment', r'schedule', r'book', r'reserve', r'meeting',
        r'come to my house', r'come to my place', r'visit my home',
        r'pool cleaner', r'hot tub technician', r'pool tech',
        r'set up an appointment', r'can i set up', r'next saturday',
        r'next week', r'this week', r'when can you'
    ]
    
    pricing_keywords = [
        r'how much', r'cost', r'price', r'pricing', r'quote',
        r'what does it cost', r'what\'s the price', r'how much for',
        r'pool cleaning cost', r'pool cleaning price'
    ]
    
    faq_keywords = [
        r'certification', r'certified', r'commercial properties',
        r'do you have', r'what are your', r'can you work on',
        r'are you certified', r'do you handle', r'what services'
    ]
    
    follow_up_keywords = [
        r'last week', r'previous', r'before', r'earlier',
        r'need to speak', r'speak to someone', r'follow up',
        r'complaint', r'issue', r'problem', r'not satisfied'
    ]
    
    for pattern in appointment_keywords:
        if re.search(pattern, combined_text):
            return "appointment_request"
    
    for pattern in pricing_keywords:
        if re.search(pattern, combined_text):
            return "pricing"
    
    for pattern in faq_keywords:
        if re.search(pattern, combined_text):
            return "faq"
    
    for pattern in follow_up_keywords:
        if re.search(pattern, combined_text):
            return "follow_up_needed"
    
    return "general_inquiry"

def get_status_display_name(status: str) -> str:
    status_display_names = {
        "appointment_request": "Appointment Request",
        "pricing": "Pricing",
        "faq": "FAQ",
        "follow_up_needed": "Follow Up Needed",
        "general_inquiry": "General Inquiry"
    }
    return status_display_names.get(status, "General Inquiry")

def get_status_color(status: str) -> str:
    status_colors = {
        "appointment_request": "#10B981",
        "pricing": "#F59E0B",
        "faq": "#8B5CF6",
        "follow_up_needed": "#EF4444",
        "general_inquiry": "#6B7280"
    }
    return status_colors.get(status, "#6B7280") 


