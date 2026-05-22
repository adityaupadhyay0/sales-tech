import logging
from typing import List, Dict, Any, Optional
import os
from qdrant_client import QdrantClient
from qdrant_client.http import models
from sentence_transformers import SentenceTransformer

logger = logging.getLogger("aros.memory")

class SemanticMemory:
    def __init__(self, collection_name: str = "aros_memory"):
        self.collection_name = collection_name
        self.qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333")
        self.client = QdrantClient(url=self.qdrant_url) if os.getenv("QDRANT_URL") else QdrantClient(":memory:")
        self.model = SentenceTransformer("all-MiniLM-L6-v2")
        self._ensure_collection()

    def _ensure_collection(self):
        try:
            self.client.get_collection(self.collection_name)
        except Exception:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=models.VectorParams(size=384, distance=models.Distance.COSINE),
            )
            logger.info(f"Created Qdrant collection: {self.collection_name}")

    async def store(self, text: str, metadata: Dict[str, Any]):
        vector = self.model.encode(text).tolist()
        self.client.upsert(
            collection_name=self.collection_name,
            points=[
                models.PointStruct(
                    id=metadata.get("id", os.urandom(16).hex()),
                    vector=vector,
                    payload=metadata
                )
            ]
        )

    async def search(self, query: str, limit: int = 5, filter_dict: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        vector = self.model.encode(query).tolist()

        query_filter = None
        if filter_dict:
            must = [models.FieldCondition(key=k, match=models.MatchValue(value=v)) for k, v in filter_dict.items()]
            query_filter = models.Filter(must=must)

        hits = self.client.search(
            collection_name=self.collection_name,
            query_vector=vector,
            query_filter=query_filter,
            limit=limit
        )
        return [hit.payload for hit in hits]

# Global Semantic Memory instance
global_memory = SemanticMemory()
