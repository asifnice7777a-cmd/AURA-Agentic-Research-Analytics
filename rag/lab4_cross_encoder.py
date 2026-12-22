from pathlib import Path

import numpy as np
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
from sentence_transformers import CrossEncoder

try:
    from .helper_utils import load_chroma
except ImportError:
    from helper_utils import load_chroma


# --------------------------------------------------
# Configuration
# --------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent

PDF_PATH = BASE_DIR / "microsoft_annual_report_2022.pdf"

COLLECTION_NAME = "microsoft_annual_report_2022"

CROSS_ENCODER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"

DEFAULT_TOP_K = 10


# --------------------------------------------------
# Lazy initialization: load models and PDF only once
# --------------------------------------------------

_chroma_collection = None
_cross_encoder = None


def initialize_rag():
    global _chroma_collection, _cross_encoder

    if _chroma_collection is None:
        embedding_function = SentenceTransformerEmbeddingFunction()

        _chroma_collection = load_chroma(
            filename=str(PDF_PATH),
            collection_name=COLLECTION_NAME,
            embedding_function=embedding_function
        )

        print(
            "Total document chunks:",
            _chroma_collection.count()
        )

    if _cross_encoder is None:
        _cross_encoder = CrossEncoder(CROSS_ENCODER_MODEL)

    return _chroma_collection, _cross_encoder


# --------------------------------------------------
# Advanced RAG Search
# --------------------------------------------------

def advanced_rag_search(
    query: str,
    generated_queries: list[str] | None = None,
    top_k: int = DEFAULT_TOP_K
):
    """
    Retrieve documents from ChromaDB and rerank them
    using CrossEncoder.

    Query expansion is optional.
    """

    if not query or not query.strip():
        return {
            "query": query,
            "results": [],
            "error": "Query cannot be empty."
        }

    if top_k < 1:
        return {
            "query": query,
            "results": [],
            "error": "top_k must be at least 1."
        }

    chroma_collection, cross_encoder = initialize_rag()

    # Original query + expanded queries
    generated_queries = generated_queries or []

    queries = [query] + [
        q for q in generated_queries
        if isinstance(q, str) and q.strip()
    ]

    # Retrieve documents from ChromaDB
    retrieval_results = chroma_collection.query(
        query_texts=queries,
        n_results=top_k,
        include=["documents", "embeddings"]
    )

    retrieved_documents = retrieval_results["documents"]

    # Deduplicate the retrieved documents
    unique_documents = set()

    for documents in retrieved_documents:
        for document in documents:
            unique_documents.add(document)

    unique_documents = list(unique_documents)

    if not unique_documents:
        return {
            "query": query,
            "results": [],
            "error": None
        }

    # CrossEncoder reranking against the original query
    pairs = []

    for doc in unique_documents:
        pairs.append([query, doc])

    scores = cross_encoder.predict(pairs)

    # Sort by relevance score
    ranked_indices = np.argsort(scores)[::-1]

    results = []

    for index in ranked_indices[:top_k]:
        results.append({
            "rank": len(results) + 1,
            "score": float(scores[index]),
            "document": unique_documents[index]
        })

    return {
        "query": query,
        "expanded_queries": generated_queries,
        "retrieved_count": len(unique_documents),
        "results": results,
        "error": None
    }


# --------------------------------------------------
# Standalone lesson tests
# --------------------------------------------------

if __name__ == "__main__":

    # Test 1: Re-ranking the long tail
    query = "What has been the investment in research and development?"

    result = advanced_rag_search(query)

    print("\n========== LONG TAIL RERANKING ==========")

    for item in result["results"]:
        print(f"\nRank: {item['rank']}")
        print(f"Score: {item['score']}")
        print(item["document"])

    # Test 2: Re-ranking with Query Expansion
    original_query = (
        "What were the most important factors that contributed "
        "to increases in revenue?"
    )

    generated_queries = [
        "What were the major drivers of revenue growth?",
        "Were there any new product launches that contributed to the increase in revenue?",
        "Did any changes in pricing or promotions impact the revenue growth?",
        "What were the key market trends that facilitated the increase in revenue?",
        "Did any acquisitions or partnerships contribute to the revenue growth?"
    ]

    result = advanced_rag_search(
        query=original_query,
        generated_queries=generated_queries
    )

    print("\n========== QUERY EXPANSION RERANKING ==========")

    for item in result["results"]:
        print(f"\nRank: {item['rank']}")
        print(f"Score: {item['score']}")
        print(item["document"])