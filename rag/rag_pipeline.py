# rag/rag_pipeline.py
# Local RAG pipeline.
# Combines document loading, chunking, embedding, and retrieval.
# All processing happens locally — no external API calls at runtime.

import logging
from pathlib import Path
from typing import Optional

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rag.document_loader import load_document, load_directory
from rag.chunker import chunk_text, chunk_documents

logger = logging.getLogger(__name__)


class RAGPipeline:
    """
    Local RAG pipeline.

    Usage:
        pipeline = RAGPipeline()
        pipeline.add_document("knowledge/english/grammar.md")
        results = pipeline.retrieve("What is the present perfect?")
        context = pipeline.build_context("What is the present perfect?")
    """

    def __init__(
        self,
        collection_name: str = "knowledge_base",
        chunk_size: int = 500,
        chunk_overlap: int = 50,
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self._vector_store = None
        self._collection_name = collection_name

    def _get_vector_store(self):
        """Lazy load vector store — only when RAG is actually used."""
        if self._vector_store is None:
            try:
                from rag.vector_store import LocalVectorStore
                self._vector_store = LocalVectorStore(
                    collection_name=self._collection_name
                )
                logger.info("RAG vector store initialized.")
            except ImportError as e:
                logger.warning("RAG dependencies not installed: %s", str(e))
                raise
        return self._vector_store

    def is_available(self) -> bool:
        """Check if RAG dependencies are installed."""
        try:
            import chromadb
            import sentence_transformers
            return True
        except ImportError:
            return False

    def _infer_metadata(self, path: Path) -> dict:
        """
        Infer document metadata from path structure, filename, and file content.
        knowledge/cefr/... → doc_type=cefr
        knowledge/grammar/... → language_area=grammar
        Extracts cefr_level from content: 'CEFR Note: B1', 'Level: A2', '## B1', etc.
        Extracts topic from filename.
        """
        import re as _re_meta
        parts = path.parts
        doc_type = "general"
        language_area = ""
        cefr_level = ""
        topic = ""

        # Infer topic from filename (snake_case → readable)
        stem = path.stem  # e.g. "tenses_complete", "irregular_verbs"
        topic = stem.replace("_", " ").lower()

        # Infer from directory structure
        if "cefr" in parts:
            doc_type = "cefr"
            language_area = "cefr"
        elif "grammar" in parts:
            doc_type = "reference"
            language_area = "grammar"
        elif "vocabulary" in parts:
            doc_type = "reference"
            language_area = "vocabulary"
        elif "collocations" in parts:
            doc_type = "reference"
            language_area = "collocations"
        elif "phrasal_verbs" in parts:
            doc_type = "reference"
            language_area = "phrasal_verbs"
        elif "mistakes" in parts:
            doc_type = "reference"
            language_area = "common_mistakes"
        elif "reading" in parts:
            doc_type = "reading"
            language_area = "reading"
        elif "writing" in parts:
            doc_type = "reference"
            language_area = "writing"
        elif "speaking" in parts:
            doc_type = "reference"
            language_area = "speaking"
        elif "exams" in parts:
            doc_type = "exam"
            language_area = "exam"
        elif "english" in parts:
            doc_type = "reference"
            # Infer language_area from filename for knowledge/english/ files
            stem = path.stem.lower()
            if "grammar" in stem:
                language_area = "grammar"
            elif "vocabulary" in stem or "vocab" in stem:
                language_area = "vocabulary"
            elif "cefr" in stem or "level" in stem:
                language_area = "cefr"
            elif "reading" in stem:
                language_area = "reading"
            elif "writing" in stem:
                language_area = "writing"
            elif "speaking" in stem:
                language_area = "speaking"
            else:
                language_area = "general"

        # Infer CEFR level from filename first
        stem = path.stem.lower()
        for lvl in ["a1", "a2", "b1", "b2", "c1", "c2"]:
            if lvl in stem:
                cefr_level = lvl.upper()
                break

        # If not found in filename, try to read first 2000 chars of file
        # Look for "CEFR Note: B1", "Level: A2", "**CEFR Note:** B1" patterns
        if not cefr_level and path.exists():
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as _f:
                    _head = _f.read(2000)
                import re as _re_cefr
                # Match: "CEFR Note: B1", "Level: A2", "CEFR: B2", "## A2", "A2 level"
                _patterns = [
                    r'CEFR\s+(?:Note|Level|note|level)?\s*:?\s*(A1|A2|B1|B2|C1|C2)',
                    r'Level\s*:\s*(A1|A2|B1|B2|C1|C2)',
                    r'\b(A1|A2|B1|B2|C1|C2)\s+(?:level|learner|Level)',
                    r'##\s+(A1|A2|B1|B2|C1|C2)\b',
                ]
                for _p in _patterns:
                    _m = _re_cefr.search(_head, _re_cefr.IGNORECASE)
                    _m = _re_cefr.search(_p, _head, _re_cefr.IGNORECASE)
                    if _m:
                        cefr_level = _m.group(1).upper()
                        break
            except Exception:
                pass

        # Refine language_area for new grammar files
        _fname = path.stem.lower()
        if language_area == "grammar":
            if "irregular" in _fname or "verb" in _fname:
                topic = "irregular verbs"
            elif "time" in _fname or "expression" in _fname:
                topic = "time expressions"
            elif "turkish" in _fname or "error" in _fname or "mistake" in _fname:
                topic = "turkish learner errors"
                language_area = "common_mistakes"
            elif "modal" in _fname:
                topic = "modal verbs"
            elif "tense" in _fname:
                topic = "tenses"
                cefr_level = cefr_level or "A2"

        return {
            "doc_type": doc_type,
            "language_area": language_area,
            "cefr_level": cefr_level,
            "topic": topic,
        }

    def add_document(self, file_path: str, extra_metadata: dict = None) -> dict:
        """
        Load a single document and add it to the vector store.
        Automatically infers metadata from path structure.
        Re-adding the same file updates existing chunks (upsert).
        Returns status dict.
        """
        path = Path(file_path)
        content = load_document(path)
        if not content:
            return {"success": False, "error": f"Could not load: {file_path}"}

        metadata = self._infer_metadata(path)
        if extra_metadata:
            metadata.update(extra_metadata)

        chunks = chunk_text(
            content,
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            source=str(path),
            metadata=metadata,
        )
        for chunk in chunks:
            chunk["filename"] = path.name
            chunk["extension"] = path.suffix.lower()

        vs = self._get_vector_store()
        count = vs.add_chunks(chunks)
        return {
            "success": True,
            "file": str(path),
            "filename": path.name,
            "chunks_added": count,
            "total_in_store": vs.count(),
            "metadata": metadata,
        }

    def add_directory(self, directory: str) -> dict:
        """
        Load all supported documents from a directory into the vector store.
        Infers metadata per file from path structure.
        """
        docs = load_directory(Path(directory))
        if not docs:
            return {"success": False, "error": f"No documents found in: {directory}"}

        total_chunks = 0
        vs = self._get_vector_store()
        results = []
        for doc in docs:
            path = Path(doc["path"])
            metadata = self._infer_metadata(path)
            doc["metadata"] = metadata
            chunks = chunk_text(
                doc["content"],
                chunk_size=self.chunk_size,
                chunk_overlap=self.chunk_overlap,
                source=doc["path"],
                metadata=metadata,
            )
            for chunk in chunks:
                chunk["filename"] = doc["filename"]
                chunk["extension"] = doc["extension"]
            added = vs.add_chunks(chunks)
            total_chunks += added
            results.append({"file": doc["filename"], "chunks": added})

        return {
            "success": True,
            "directory": directory,
            "documents_loaded": len(docs),
            "chunks_added": total_chunks,
            "total_in_store": vs.count(),
            "files": results,
        }

    def search(self, query: str, n_results: int = 5,
               language_area: str = "", learner_level: str = "") -> list[dict]:
        """
        Search with optional reranking.
        Alias used by orchestrator and stream endpoint.
        """
        return self.retrieve_reranked(query, n_results=n_results,
                                      language_area=language_area,
                                      learner_level=learner_level)

    def retrieve_reranked(self, query: str, n_results: int = 5,
                          language_area: str = "", learner_level: str = "") -> list[dict]:
        """
        Retrieve chunks and apply simple reranking:
        final_score = cosine_similarity + keyword_overlap_bonus + topic_match_bonus
        """
        if not self.is_available():
            return []
        try:
            vs = self._get_vector_store()
            if vs.count() == 0:
                return []
            # Fetch more candidates for reranking
            candidates = vs.search(query, n_results=min(n_results * 3, 20))
            if not candidates:
                return []
            # Rerank
            query_terms = set(query.lower().split())
            reranked = []
            for chunk in candidates:
                score = chunk.get("similarity", 0.0)
                text_lower = chunk.get("text", "").lower()
                heading_lower = chunk.get("heading", "").lower()
                topic_lower = chunk.get("topic", "").lower()
                chunk_lang_area = chunk.get("language_area", "")
                # Keyword overlap bonus (0..0.15)
                text_words = set(text_lower.split())
                overlap = len(query_terms & text_words)
                kw_bonus = min(overlap * 0.015, 0.15)
                # Heading match bonus (0..0.1)
                heading_bonus = 0.0
                for qt in query_terms:
                    if len(qt) > 3 and qt in heading_lower:
                        heading_bonus = min(heading_bonus + 0.05, 0.1)
                # Topic match bonus (0..0.1)
                topic_bonus = 0.0
                for qt in query_terms:
                    if len(qt) > 3 and qt in topic_lower:
                        topic_bonus = min(topic_bonus + 0.05, 0.1)
                # Language area preference bonus (0..0.05)
                la_bonus = 0.05 if (language_area and chunk_lang_area == language_area) else 0.0
                # CEFR compatibility bonus (0..0.08) — prefer chunks matching learner level
                cefr_bonus = 0.0
                chunk_cefr = chunk.get("cefr_level", "")
                if learner_level and chunk_cefr:
                    _level_order = {"A1":1,"A2":2,"B1":3,"B2":4,"C1":5,"C2":6}
                    _learner_n = _level_order.get(learner_level.upper(), 3)
                    _chunk_n   = _level_order.get(chunk_cefr.upper(), 3)
                    _diff = abs(_learner_n - _chunk_n)
                    if _diff == 0:   cefr_bonus = 0.08  # exact match
                    elif _diff == 1: cefr_bonus = 0.04  # adjacent level
                    elif _diff == 2: cefr_bonus = 0.01  # 2 levels away
                    # 3+ levels away: 0 bonus (no penalty — still retrievable)
                final_score = score + kw_bonus + heading_bonus + topic_bonus + la_bonus + cefr_bonus
                chunk["final_score"] = round(final_score, 4)
                reranked.append(chunk)
            reranked.sort(key=lambda x: x.get("final_score", 0), reverse=True)
            return reranked[:n_results]
        except Exception as e:
            logger.warning("RAG retrieve_reranked failed: %s", str(e))
            return []

    def retrieve(self, query: str, n_results: int = 5) -> list[dict]:
        """
        Retrieve the most relevant chunks for a query.
        Returns empty list if RAG is unavailable or store is empty.
        """
        if not self.is_available():
            logger.debug("RAG not available — dependencies not installed.")
            return []
        try:
            vs = self._get_vector_store()
            if vs.count() == 0:
                return []
            return vs.search(query, n_results=n_results)
        except Exception as e:
            logger.warning("RAG retrieval failed: %s", str(e))
            return []

    def build_context(self, query: str, n_results: int = 3, max_chars: int = 1500) -> str:
        """
        Build a context string from retrieved chunks for prompt injection.
        Returns empty string if no relevant context found.
        """
        hits = self.retrieve(query, n_results=n_results)
        if not hits:
            return ""

        parts = ["Relevant context from local knowledge base:"]
        total_chars = 0
        for hit in hits:
            text = hit["text"]
            source = hit.get("filename", hit.get("source", ""))
            if total_chars + len(text) > max_chars:
                remaining = max_chars - total_chars
                if remaining > 100:
                    text = text[:remaining] + "..."
                else:
                    break
            parts.append(f"[Source: {source}]\n{text}")
            total_chars += len(text)

        return "\n\n".join(parts)

    def status(self) -> dict:
        """Return RAG pipeline status including indexed sources."""
        available = self.is_available()
        if not available:
            return {
                "available": False,
                "reason": "Dependencies not installed (chromadb, sentence-transformers)",
                "install_command": "pip install chromadb sentence-transformers",
            }
        try:
            vs = self._get_vector_store()
            sources = vs.list_sources()
            return {
                "available": True,
                "chunks_in_store": vs.count(),
                "collection": self._collection_name,
                "indexed_files": len(sources),
                "sources": sources,
            }
        except Exception as e:
            return {"available": False, "reason": str(e)}