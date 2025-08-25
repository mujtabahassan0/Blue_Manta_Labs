import logging
from typing import Dict, List, Any, Optional
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, Filter, FieldCondition, MatchValue, PointStruct
import uuid

logger = logging.getLogger(__name__)

class QdrantUtils:
    def __init__(self, client: QdrantClient):
        self.client = client
        self._collection_cache = {}
        self._collection_cache_populated = False
    
    def _populate_collection_cache(self):
        try:
            if not self._collection_cache_populated:
                collections = self.client.get_collections()
                self._collection_cache = {col.name: True for col in collections.collections}
                self._collection_cache_populated = True
                logger.debug(f"Populated collection cache with {len(self._collection_cache)} collections")
        except Exception as e:
            logger.error(f"Error populating collection cache: {str(e)}")
            self._collection_cache = {}
    
    def collection_exists(self, collection_name: str) -> bool:
        self._populate_collection_cache()
        return self._collection_cache.get(collection_name, False)
    
    def ensure_collection_exists(self, collection_name: str, vector_size: int = 384):
        try:
            if not self.collection_exists(collection_name):
                self.client.create_collection(
                    collection_name=collection_name,
                    vectors_config=VectorParams(
                        size=vector_size,
                        distance=Distance.COSINE
                    )
                )
                self._collection_cache[collection_name] = True
                logger.info(f"Created collection: {collection_name}")
        except Exception as e:
            logger.error(f"Error ensuring collection exists: {str(e)}")
            raise
    
    def create_filter(self, conditions: List[Dict[str, Any]]) -> Filter:
        field_conditions = []
        for condition in conditions:
            field_conditions.append(
                FieldCondition(
                    key=condition['key'],
                    match=MatchValue(value=condition['value'])
                )
            )
        return Filter(must=field_conditions)
    
    def batch_upsert_points(self, collection_name: str, points: List[PointStruct], batch_size: int = 100):
        try:
            for i in range(0, len(points), batch_size):
                batch = points[i:i + batch_size]
                self.client.upsert(
                    collection_name=collection_name,
                    points=batch
                )
                logger.debug(f"Upserted batch {i//batch_size + 1} with {len(batch)} points")
        except Exception as e:
            logger.error(f"Error in batch upsert: {str(e)}")
            raise
    
    def search_with_filter(self, collection_name: str, query_vector: List[float], 
                          filter_conditions: List[Dict[str, Any]] = None, 
                          limit: int = 5, score_threshold: float = 0.3):
        try:
            if not self.collection_exists(collection_name):
                logger.warning(f"Collection {collection_name} does not exist")
                return []
            
            search_params = {
                "collection_name": collection_name,
                "query_vector": query_vector,
                "limit": limit,
                "score_threshold": score_threshold
            }
            
            if filter_conditions:
                search_params["query_filter"] = self.create_filter(filter_conditions)
            
            return self.client.search(**search_params)
        except Exception as e:
            logger.error(f"Error in search_with_filter: {str(e)}")
            return []
    
    def count_and_delete_with_filter(self, collection_name: str, filter_conditions: List[Dict[str, Any]]) -> Dict[str, Any]:
        try:
            if not self.collection_exists(collection_name):
                return {
                    "success": False, 
                    "message": f"Collection {collection_name} does not exist", 
                    "deleted_count": 0
                }
            
            filter_obj = self.create_filter(filter_conditions)
            
            count_result = self.client.count(
                collection_name=collection_name,
                count_filter=filter_obj
            )
            
            self.client.delete(
                collection_name=collection_name,
                points_selector=filter_obj
            )
            
            deleted_count = count_result.count
            logger.info(f"Deleted {deleted_count} points from collection: {collection_name}")
            
            return {
                "success": True,
                "message": f"Successfully deleted {deleted_count} embeddings",
                "deleted_count": deleted_count
            }
        except Exception as e:
            logger.error(f"Error in count_and_delete_with_filter: {str(e)}")
            return {
                "success": False,
                "message": f"Error deleting embeddings: {str(e)}",
                "deleted_count": 0
            }
    
    def invalidate_cache(self):
        self._collection_cache = {}
        self._collection_cache_populated = False
        logger.debug("Collection cache invalidated") 