# rag/chunker.py
# Text chunking for RAG pipeline.
# Splits documents into overlapping chunks for embedding and retrieval.
# Markdown-aware: keeps section headings with their content.

import logging
import re
from typing import Optional

logger = logging.getLogger(__name__)


def _extract_markdown_sections(text: str) -> list[dict]:
    """
    Split a markdown document into sections by heading.
    Each section carries its heading as context prefix.
    Returns list of {heading, body, level} dicts.
    """
    # Match lines starting with 1-4 # characters
    heading_pattern = re.compile(r'^(#{1,4})\s+(.+)$', re.MULTILINE)
    matches = list(heading_pattern.finditer(text))

    if not matches:
        return [{"heading": "", "body": text, "level": 0}]

    sections = []
    for i, match in enumerate(matches):
        heading_level = len(match.group(1))
        heading_text = match.group(2).strip()
        body_start = match.end()
        body_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[body_start:body_end].strip()
        if body:
            sections.append({
                "heading": heading_text,
                "body": body,
                "level": heading_level,
            })

    # Also capture content before first heading
    if matches and matches[0].start() > 0:
        preamble = text[:matches[0].start()].strip()
        if preamble:
            sections.insert(0, {"heading": "", "body": preamble, "level": 0})

    return sections


def chunk_text(
    text: str,
    chunk_size: int = 500,
    chunk_overlap: int = 50,
    source: str = "",
    metadata: dict = None,
) -> list[dict]:
    """
    Split text into overlapping chunks suitable for embedding.
    Markdown-aware: preserves section heading context in each chunk.

    Args:
        text: The full document text.
        chunk_size: Target size of each chunk in characters.
        chunk_overlap: Number of characters to overlap between chunks.
        source: Source file path or identifier for metadata.
        metadata: Extra metadata fields to attach to every chunk.

    Returns:
        List of chunk dicts with text, index, heading, and metadata.
    """
    if not text or len(text.strip()) < 10:
        return []

    metadata = metadata or {}

    # Clean up whitespace
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = re.sub(r' {2,}', ' ', text)
    text = text.strip()

    # Detect markdown and split by sections first
    is_markdown = source.endswith(('.md', '.markdown')) or '##' in text[:500]
    if is_markdown:
        sections = _extract_markdown_sections(text)
    else:
        sections = [{"heading": "", "body": text, "level": 0}]

    chunks = []
    chunk_index = 0

    for section in sections:
        heading = section["heading"]
        body = section["body"]
        # Prepend heading to body so context is preserved in every chunk
        full_section = (f"{heading}\n\n{body}".strip()) if heading else body

        start = 0
        while start < len(full_section):
            end = start + chunk_size

            if end < len(full_section):
                search_start = max(start + chunk_size - 100, start)
                search_text = full_section[search_start:end + 100]

                para_break = search_text.rfind('\n\n')
                if para_break > 0:
                    end = search_start + para_break
                else:
                    sentence_end = max(
                        search_text.rfind('. '),
                        search_text.rfind('! '),
                        search_text.rfind('? '),
                    )
                    if sentence_end > 0:
                        end = search_start + sentence_end + 1

            chunk_content = full_section[start:end].strip()

            if len(chunk_content) > 20:
                chunk_data = {
                    "text": chunk_content,
                    "chunk_index": chunk_index,
                    "source": source,
                    "heading": heading,
                    "char_start": start,
                    "char_end": end,
                    "char_count": len(chunk_content),
                }
                chunk_data.update(metadata)
                chunks.append(chunk_data)
                chunk_index += 1

            start = end - chunk_overlap
            if start <= 0:
                start = end

    logger.debug("Chunked '%s' into %d chunks (markdown=%s)",
                 source or "text", len(chunks), is_markdown)
    return chunks


def chunk_documents(documents: list[dict], chunk_size: int = 500,
                    chunk_overlap: int = 50) -> list[dict]:
    """
    Chunk a list of loaded documents.
    Each document dict should have 'content', 'path', and optional 'metadata' keys.
    """
    all_chunks = []
    for doc in documents:
        content = doc.get("content", "")
        source = doc.get("path", doc.get("filename", "unknown"))
        extra_meta = doc.get("metadata", {})
        chunks = chunk_text(content, chunk_size=chunk_size,
                            chunk_overlap=chunk_overlap,
                            source=source, metadata=extra_meta)
        for chunk in chunks:
            chunk["filename"] = doc.get("filename", "")
            chunk["extension"] = doc.get("extension", "")
        all_chunks.extend(chunks)
    logger.info("Total chunks from %d documents: %d", len(documents), len(all_chunks))
    return all_chunks