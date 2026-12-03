# rag/document_loader.py
# Local document loader for RAG pipeline.
# Loads PDF, TXT, MD, DOCX files from local disk only.
# Nothing is uploaded to external services.

import logging
from pathlib import Path
from typing import Optional

logger = logging.getLogger(__name__)

# Supported extensions and their loaders
SUPPORTED_EXTENSIONS = {".txt", ".md", ".py", ".json", ".csv"}

# Optional: PDF and DOCX support (requires extra packages)
try:
    import pdfplumber
    SUPPORTED_EXTENSIONS.add(".pdf")
    PDF_AVAILABLE = True
except ImportError:
    PDF_AVAILABLE = False
    logger.debug("pdfplumber not installed — PDF loading unavailable.")

try:
    import docx
    SUPPORTED_EXTENSIONS.add(".docx")
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False
    logger.debug("python-docx not installed — DOCX loading unavailable.")


def load_text_file(path: Path) -> str:
    """Load a plain text, markdown, or code file."""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except Exception as e:
        logger.error("Failed to read %s: %s", path, str(e))
        return ""


def load_pdf(path: Path) -> str:
    """Load text from a PDF file using pdfplumber."""
    if not PDF_AVAILABLE:
        raise ImportError("pdfplumber is not installed. Run: pip install pdfplumber")
    try:
        import pdfplumber
        pages = []
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    pages.append(text.strip())
        return "\n\n".join(pages)
    except Exception as e:
        logger.error("Failed to read PDF %s: %s", path, str(e))
        return ""


def load_docx(path: Path) -> str:
    """Load text from a DOCX file."""
    if not DOCX_AVAILABLE:
        raise ImportError("python-docx is not installed. Run: pip install python-docx")
    try:
        import docx as docx_lib
        doc = docx_lib.Document(str(path))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n\n".join(paragraphs)
    except Exception as e:
        logger.error("Failed to read DOCX %s: %s", path, str(e))
        return ""


def load_document(path: Path) -> Optional[str]:
    """
    Load a document from local disk.
    Returns the text content or None if unsupported/failed.
    """
    path = Path(path)
    if not path.exists():
        logger.warning("Document not found: %s", path)
        return None

    ext = path.suffix.lower()

    if ext in (".txt", ".md", ".markdown", ".py", ".json", ".csv"):
        return load_text_file(path)
    elif ext == ".pdf":
        return load_pdf(path)
    elif ext == ".docx":
        return load_docx(path)
    else:
        logger.warning("Unsupported file type: %s", ext)
        return None


def load_directory(directory: Path, recursive: bool = True) -> list[dict]:
    """
    Load all supported documents from a directory.
    Returns list of {"path": str, "content": str, "extension": str}.
    """
    directory = Path(directory)
    if not directory.exists():
        logger.warning("Directory not found: %s", directory)
        return []

    pattern = "**/*" if recursive else "*"
    results = []

    for file_path in directory.glob(pattern):
        if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_EXTENSIONS:
            content = load_document(file_path)
            if content and len(content.strip()) > 10:
                results.append({
                    "path": str(file_path),
                    "filename": file_path.name,
                    "extension": file_path.suffix.lower(),
                    "content": content,
                    "char_count": len(content),
                })
                logger.debug("Loaded: %s (%d chars)", file_path.name, len(content))

    logger.info("Loaded %d documents from %s", len(results), directory)
    return results