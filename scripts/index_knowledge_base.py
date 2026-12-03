"""
scripts/index_knowledge_base.py
Index all knowledge base documents into the local vector store.
Run this script whenever new documents are added to the knowledge/ folder.
Safe to re-run — upsert ensures no duplicates.
"""
import sys
import logging
from pathlib import Path

# Project root
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)


def main():
    from rag.rag_pipeline import RAGPipeline

    pipeline = RAGPipeline(chunk_size=600, chunk_overlap=80)

    if not pipeline.is_available():
        print("ERROR: RAG dependencies not installed.")
        print("Run: pip install chromadb sentence-transformers")
        sys.exit(1)

    knowledge_dir = BASE_DIR / "knowledge"
    if not knowledge_dir.exists():
        print(f"ERROR: knowledge/ directory not found at {knowledge_dir}")
        sys.exit(1)

    # Find all markdown files
    md_files = sorted(knowledge_dir.rglob("*.md"))
    txt_files = sorted(knowledge_dir.rglob("*.txt"))
    all_files = md_files + txt_files

    if not all_files:
        print("No documents found in knowledge/")
        sys.exit(0)

    print(f"\nIndexing {len(all_files)} documents from {knowledge_dir}")
    print("=" * 60)

    total_chunks = 0
    results = []

    for file_path in all_files:
        rel = file_path.relative_to(BASE_DIR)
        result = pipeline.add_document(str(file_path))
        if result["success"]:
            chunks = result["chunks_added"]
            total_chunks += chunks
            meta = result.get("metadata", {})
            lang_area = meta.get("language_area", "general")
            print(f"  OK  {rel}  ({chunks} chunks, area={lang_area})")
            results.append({"file": str(rel), "chunks": chunks, "status": "ok"})
        else:
            print(f"  FAIL {rel}  error={result.get('error','unknown')}")
            results.append({"file": str(rel), "chunks": 0, "status": "fail"})

    print("=" * 60)

    # Final status
    status = pipeline.status()
    print(f"\nIndexing complete.")
    print(f"  Files processed : {len(all_files)}")
    print(f"  Chunks added    : {total_chunks}")
    print(f"  Total in store  : {status.get('chunks_in_store', 0)}")
    print(f"  Indexed files   : {status.get('indexed_files', 0)}")
    print()

    # Show sources
    sources = status.get("sources", [])
    if sources:
        print("Indexed sources:")
        for s in sources:
            print(f"  - {s}")

    print("\nDone. Knowledge base is ready for RAG queries.")


if __name__ == "__main__":
    main()