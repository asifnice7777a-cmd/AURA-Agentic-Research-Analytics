from pathlib import Path
from uuid import uuid4

import chromadb
from chromadb.utils.embedding_functions import (
    SentenceTransformerEmbeddingFunction,
)
from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader


# --------------------------------------------------
# Configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "user_uploads"
DB_DIR = BASE_DIR / "user_documents_db"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
DB_DIR.mkdir(parents=True, exist_ok=True)

COLLECTION_NAME = "aura_user_documents"

_client = None
_collection = None

text_splitter = RecursiveCharacterTextSplitter(
    chunk_size=900,
    chunk_overlap=120,
    separators=["\n\n", "\n", ". ", " ", ""],
)


# --------------------------------------------------
# Persistent ChromaDB initialization
# --------------------------------------------------

def get_collection():
    global _client, _collection

    if _collection is None:
        _client = chromadb.PersistentClient(path=str(DB_DIR))

        embedding_function = SentenceTransformerEmbeddingFunction()

        _collection = _client.get_or_create_collection(
            name=COLLECTION_NAME,
            embedding_function=embedding_function,
            metadata={"hnsw:space": "cosine"},
        )

    return _collection


# --------------------------------------------------
# PDF indexing
# --------------------------------------------------

def index_pdf(
    file_path: str | Path,
    file_id: str,
    filename: str,
) -> dict:
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(file_path)

    reader = PdfReader(str(file_path))

    documents = []
    metadatas = []
    ids = []

    for page_number, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""

        if not page_text.strip():
            continue

        chunks = text_splitter.split_text(page_text)

        for chunk_index, chunk in enumerate(chunks):
            documents.append(chunk)
            metadatas.append({
                "file_id": file_id,
                "filename": filename,
                "page": page_number,
            })
            ids.append(f"{file_id}_{page_number}_{chunk_index}_{uuid4().hex[:8]}")

    if not documents:
        raise ValueError("No extractable text found in this PDF.")

    collection = get_collection()

    collection.add(
        ids=ids,
        documents=documents,
        metadatas=metadatas,
    )

    return {
        "file_id": file_id,
        "filename": filename,
        "pages": len(reader.pages),
        "chunks": len(documents),
        "indexed": True,
    }


# --------------------------------------------------
# User document retrieval
# --------------------------------------------------

def search_user_documents(
    query: str,
    top_k: int = 5,
) -> dict:
    if not query or not query.strip():
        return {
            "query": query,
            "results": [],
            "error": "Query cannot be empty.",
        }

    collection = get_collection()

    if collection.count() == 0:
        return {
            "query": query,
            "results": [],
            "error": "No user documents have been indexed.",
        }

    results = collection.query(
        query_texts=[query],
        n_results=min(top_k, collection.count()),
        include=["documents", "metadatas", "distances"],
    )

    items = []

    for index, document in enumerate(results["documents"][0]):
        metadata = results["metadatas"][0][index]

        items.append({
            "rank": index + 1,
            "filename": metadata["filename"],
            "page": metadata["page"],
            "document": document,
            "distance": results["distances"][0][index],
        })

    return {
        "query": query,
        "retrieved_count": len(items),
        "results": items,
        "error": None,
    }


# --------------------------------------------------
# Document deletion
# --------------------------------------------------

def delete_document(file_id: str) -> int:
    collection = get_collection()

    existing = collection.get(
        where={"file_id": file_id},
        include=[],
    )

    ids = existing["ids"]

    if ids:
        collection.delete(ids=ids)

    return len(ids)
