import logging
from typing import Optional
import chromadb
from sentence_transformers import SentenceTransformer

import sys
from pathlib import Path
# Add project root to sys.path so config can be imported when running as a module
sys.path.append(str(Path(__file__).parent.parent.parent))

from config import CHROMA_DIR, EMBEDDING_MODEL

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize model lazily to avoid loading it on every import if not needed
_model = None

def get_model():
    global _model
    if _model is None:
        logger.info("Loading sentence-transformers model: %s", EMBEDDING_MODEL)
        _model = SentenceTransformer(EMBEDDING_MODEL)
    return _model

def get_chroma_client():
    """Return a persistent ChromaDB client at CHROMA_DIR."""
    return chromadb.PersistentClient(path=str(CHROMA_DIR))

def get_or_create_collection(name: str = "legal_corpus"):
    """Return the legal_corpus collection, creating if absent."""
    client = get_chroma_client()
    return client.get_or_create_collection(name=name)

def embed(texts: list[str]) -> list[list[float]]:
    """Embed a list of texts using local sentence-transformers model."""
    model = get_model()
    # model.encode returns a numpy array, convert to list of lists
    embeddings = model.encode(texts, show_progress_bar=False)
    return embeddings.tolist()

def retrieve(query: str, k: int = 5, filter_dict: Optional[dict] = None) -> list[dict]:
    """Return top-k chunks. Each result: {text, source, section, score}."""
    collection = get_or_create_collection()
    
    try:
        model = get_model()
        query_embedding = model.encode([query])[0].tolist()
        
        results = collection.query(
            query_embeddings=[query_embedding],
            n_results=k,
            where=filter_dict
        )
        
        formatted_results = []
        if results and results.get("documents") and results["documents"][0]:
            docs = results["documents"][0]
            metadatas = results["metadatas"][0]
            distances = results["distances"][0] if "distances" in results else [0] * len(docs)
            chunk_ids = results["ids"][0] if "ids" in results else [""] * len(docs)
            
            for doc, meta, dist, chunk_id in zip(docs, metadatas, distances, chunk_ids):
                if dist > 0.7:
                    continue
                res = {
                    "text": doc,
                    "source": meta.get("source", "Unknown"),
                    "section": meta.get("section", None),
                    "score": dist,
                    "chunk_id": chunk_id
                }
                formatted_results.append(res)
                
        return formatted_results
    except Exception as e:
        logger.error("Error retrieving documents: %s", e)
        return []
