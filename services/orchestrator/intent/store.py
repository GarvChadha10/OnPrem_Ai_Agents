import os
import yaml
import logging
from typing import List, Dict, Tuple
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)

QDRANT_HOST = os.getenv("QDRANT_HOST", "qdrant")
QDRANT_PORT = int(os.getenv("QDRANT_PORT", "6333"))
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")

COLLECTION_NAME = "intents_v1"
EMBEDDING_MODEL_NAME = "multi-qa-MiniLM-L6-cos-v1"

class IntentStore:
    _instance = None

    @classmethod
    def instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.model = SentenceTransformer(EMBEDDING_MODEL_NAME)
        self.client = QdrantClient(
            url=f"http://{QDRANT_HOST}:{QDRANT_PORT}",
            api_key=QDRANT_API_KEY
        )
        self._ensure_collection()

    def _ensure_collection(self):
        try:
            collections = self.client.get_collections().collections
            names = [c.name for c in collections]
            if COLLECTION_NAME not in names:
                logger.info(f"Creating Qdrant collection: {COLLECTION_NAME}")
                self.client.create_collection(
                    collection_name=COLLECTION_NAME,
                    vectors_config=VectorParams(size=384, distance=Distance.COSINE),
                )
        except Exception as e:
            logger.error(f"Error ensuring Qdrant collection: {e}")

    def check_is_seeded(self) -> bool:
        """Check if the intents collection has any points."""
        try:
            res = self.client.count(collection_name=COLLECTION_NAME)
            return res.count > 0
        except Exception as e:
            logger.warning(f"Error checking if seeded: {e}")
            return False

    def embed(self, text: str) -> List[float]:
        return self.model.encode(text).tolist()

    def search_intent(self, query: str, top_k: int = 3) -> List[Dict]:
        """
        Returns a list of dicts: [{"intent": "hr_leave", "score": 0.88}, ...]
        """
        try:
            vector = self.embed(query)
            hits = self.client.search(
                collection_name=COLLECTION_NAME,
                query_vector=vector,
                limit=top_k
            )
            
            results = []
            seen_intents = set()
            for hit in hits:
                intent = hit.payload.get("intent")
                if intent and intent not in seen_intents:
                    results.append({"intent": intent, "score": hit.score})
                    seen_intents.add(intent)
            return results
        except Exception as e:
            logger.error(f"Search error in Qdrant: {e}")
            return []
