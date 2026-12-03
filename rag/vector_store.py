# rag/vector_store.py
# Local vector store using ChromaDB.
# All embeddings and vectors stored locally — nothing sent externally.
# Uses sentence-transformers for local embedding generation.
#
# INTERNET USAGE:
#   INSTALLATION: Downloads embedding model once from HuggingFace.
#   RUNTIME: Completely offline after first download.

import logging
import json
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


def _get_embedding_model():
    """Load the local sentence-transformer embedding model."""
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer("all-MiniLM-L6-v2")
        logger.info("Embedding model loaded: all-MiniLM-L6-v2")
        return model
    except ImportError:
        raise ImportError(
            "sentence-transformers is not installed. "
            "Run: pip install sentence-transformers"
        )


def _get_chroma_client(persist_dir: str):
    """Get a local ChromaDB client."""
    try:
        import chromadb
        client = chromadb.PersistentClient(path=persist_dir)
        return client
    except ImportError:
        raise ImportError(
            "chromadb is not installed. "
            "Run: pip install chromadb"
        )


class LocalVectorStore:
    """
    Local vector store for RAG.
    Stores document chunks as embeddings in ChromaDB on local disk.
    No external API calls at runtime.
    """

    def __init__(
        self,
        collection_name: str = "knowledge_base",
        persist_dir: str = None,
    ):
        if persist_dir is None:
            base = Path(__file__).resolve().parent.parent
            persist_dir = str(base / "embeddings" / "chroma")

        Path(persist_dir).mkdir(parents=True, exist_ok=True)
        self.persist_dir = persist_dir
        self.collection_name = collection_name
        self._client = None
        self._collection = None
        self._embedding_model = None

    def _ensure_ready(self):
        """Lazy initialization — only load models when first needed."""
        if self._client is None:
            self._client = _get_chroma_client(self.persist_dir)
            self._collection = self._client.get_or_create_collection(
                name=self.collection_name,
                metadata={"hnsw:space": "cosine"},
            )
            logger.info("ChromaDB collection '%s' ready at %s",
                        self.collection_name, self.persist_dir)
        if self._embedding_model is None:
            self._embedding_model = _get_embedding_model()

    def _make_chunk_id(self, chunk: dict, index: int) -> str:
        """Generate a stable, unique ID for a chunk based on source + index."""
        source = chunk.get("source", "doc")
        chunk_idx = chunk.get("chunk_index", index)
        raw = f"{source}::chunk::{chunk_idx}"
        return raw.replace("/", "_").replace("\\", "_").replace(":", "_")[:200]

    def add_chunks(self, chunks: list[dict], skip_duplicates: bool = True) -> int:
        """
        Add document chunks to the vector store.
        Each chunk must have 'text', 'chunk_index', 'source'.
        Uses upsert — re-adding the same file updates existing chunks.
        Returns number of chunks upserted.
        """
        self._ensure_ready()
        if not chunks:
            return 0

        documents = []
        embeddings = []
        metadatas = []
        ids = []

        texts = [c["text"] for c in chunks]
        logger.info("Generating embeddings for %d chunks...", len(texts))
        vecs = self._embedding_model.encode(texts, show_progress_bar=False).tolist()

        for i, (chunk, vec) in enumerate(zip(chunks, vecs)):
            chunk_id = self._make_chunk_id(chunk, i)
            documents.append(chunk["text"])
            embeddings.append(vec)
            # Build rich metadata — only string/int/float/bool allowed in ChromaDB
            meta = {
                "source": str(chunk.get("source", "")),
                "filename": str(chunk.get("filename", "")),
                "chunk_index": int(chunk.get("chunk_index", i)),
                "char_count": int(chunk.get("char_count", len(chunk["text"]))),
                "heading": str(chunk.get("heading", "")),
                "doc_type": str(chunk.get("doc_type", "general")),
                "cefr_level": str(chunk.get("cefr_level", "")),
                "topic": str(chunk.get("topic", "")),
                "language_area": str(chunk.get("language_area", "")),
            }
            metadatas.append(meta)
            ids.append(chunk_id)

        # Upsert in batches of 100
        batch_size = 100
        for i in range(0, len(documents), batch_size):
            self._collection.upsert(
                documents=documents[i:i+batch_size],
                embeddings=embeddings[i:i+batch_size],
                metadatas=metadatas[i:i+batch_size],
                ids=ids[i:i+batch_size],
            )

        logger.info("Upserted %d chunks to vector store.", len(chunks))
        return len(chunks)

    def search(self, query: str, n_results: int = 5,
               filter_metadata: dict = None) -> list[dict]:
        """
        Search for relevant chunks given a query string.
        Optionally filter by metadata fields (e.g. cefr_level, doc_type).
        Returns list of results with text, source, heading, and similarity score.
        """
        self._ensure_ready()
        count = self._collection.count()
        if count == 0:
            return []

        query_vec = self._embedding_model.encode([query], show_progress_bar=False).tolist()

        query_kwargs = dict(
            query_embeddings=query_vec,
            n_results=min(n_results, count),
        )
        if filter_metadata:
            # ChromaDB where clause: {"field": "value"} or {"$and": [...]}
            query_kwargs["where"] = filter_metadata

        results = self._collection.query(**query_kwargs)

        hits = []
        if results and results.get("documents"):
            for doc, meta, dist in zip(
                results["documents"][0],
                results["metadatas"][0],
                results["distances"][0],
            ):
                hits.append({
                    "text": doc,
                    "source": meta.get("source", ""),
                    "filename": meta.get("filename", ""),
                    "heading": meta.get("heading", ""),
                    "chunk_index": meta.get("chunk_index", 0),
                    "doc_type": meta.get("doc_type", ""),
                    "cefr_level": meta.get("cefr_level", ""),
                    "language_area": meta.get("language_area", ""),
                    "similarity": round(1 - dist, 4),
                })

        return hits

    def list_sources(self) -> list[str]:
        """Return a list of unique source files in the store."""
        self._ensure_ready()
        try:
            all_items = self._collection.get(include=["metadatas"])
            sources = list({m.get("filename", "") for m in all_items["metadatas"]})
            return sorted(s for s in sources if s)
        except Exception:
            return []

    def count(self) -> int:
        """Return total number of chunks stored."""
        self._ensure_ready()
        return self._collection.count()

    def clear(self) -> None:
        """Remove all documents from the collection."""
        self._ensure_ready()
        self._client.delete_collection(self.collection_name)
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        logger.info("Vector store collection cleared.")