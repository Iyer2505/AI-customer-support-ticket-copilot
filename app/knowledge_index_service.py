from functools import lru_cache
from pathlib import Path
from typing import Any

import chromadb
from sentence_transformers import SentenceTransformer


BASE_DIR = Path(__file__).resolve().parent.parent
CHROMA_PATH = BASE_DIR / "chroma_db"

COLLECTION_NAME = "support_knowledge"
EMBEDDING_MODEL = (
    "sentence-transformers/all-MiniLM-L6-v2"
)

CHUNK_SIZE = 180
CHUNK_OVERLAP = 40


class KnowledgeIndexError(Exception):
    """
    Raised when knowledge indexing cannot be completed.
    """


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    """
    Load and cache the local embedding model.
    """
    try:
        return SentenceTransformer(
            EMBEDDING_MODEL
        )

    except Exception as exc:
        raise KnowledgeIndexError(
            "The embedding model could not be loaded."
        ) from exc


@lru_cache(maxsize=1)
def get_chroma_client() -> Any:
    """
    Return the persistent local Chroma client.
    """
    try:
        CHROMA_PATH.mkdir(
            parents=True,
            exist_ok=True,
        )

        return chromadb.PersistentClient(
            path=str(CHROMA_PATH)
        )

    except Exception as exc:
        raise KnowledgeIndexError(
            "The Chroma vector database "
            "could not be opened."
        ) from exc


def get_knowledge_collection():
    """
    Return the application's knowledge collection.
    """
    try:
        client = get_chroma_client()

        return client.get_or_create_collection(
            name=COLLECTION_NAME,
            metadata={
                "description": (
                    "Customer support "
                    "knowledge-base chunks"
                ),
                "hnsw:space": "cosine",
            },
        )

    except Exception as exc:
        raise KnowledgeIndexError(
            "The knowledge vector store "
            "is unavailable."
        ) from exc


def normalise_text(
    text: str,
) -> str:
    """
    Remove unnecessary whitespace from text.
    """
    return " ".join(
        text.split()
    ).strip()


def split_text_into_chunks(
    text: str,
    *,
    chunk_size: int = CHUNK_SIZE,
    overlap: int = CHUNK_OVERLAP,
) -> list[str]:
    """
    Split text into overlapping word-based chunks.
    """
    cleaned_text = normalise_text(
        text
    )

    if not cleaned_text:
        return []

    if chunk_size <= 0:
        raise ValueError(
            "Chunk size must be greater than zero."
        )

    if overlap < 0:
        raise ValueError(
            "Chunk overlap cannot be negative."
        )

    if overlap >= chunk_size:
        raise ValueError(
            "Chunk overlap must be smaller "
            "than the chunk size."
        )

    words = cleaned_text.split()

    if len(words) <= chunk_size:
        return [
            cleaned_text
        ]

    step = chunk_size - overlap
    chunks: list[str] = []

    for start_index in range(
        0,
        len(words),
        step,
    ):
        end_index = (
            start_index + chunk_size
        )

        chunk_words = words[
            start_index:end_index
        ]

        if not chunk_words:
            continue

        chunk = " ".join(
            chunk_words
        ).strip()

        if chunk:
            chunks.append(
                chunk
            )

        if end_index >= len(words):
            break

    return chunks


def delete_article_vectors(
    article_id: int,
) -> None:
    """
    Delete all vectors belonging to one article.
    """
    if not isinstance(
        article_id,
        int,
    ):
        raise KnowledgeIndexError(
            "The article ID is invalid."
        )

    try:
        collection = get_knowledge_collection()

        collection.delete(
            where={
                "article_id": article_id
            }
        )

    except Exception as exc:
        raise KnowledgeIndexError(
            "Existing article vectors "
            "could not be removed."
        ) from exc


def index_knowledge_article(
    article: dict,
) -> int:
    """
    Chunk, embed and index one knowledge article.

    Returns the number of stored chunks.
    """
    article_id = article.get(
        "id"
    )

    title = str(
        article.get(
            "title",
            "",
        )
    ).strip()

    content = str(
        article.get(
            "content",
            "",
        )
    ).strip()

    original_filename = str(
        article.get(
            "original_filename",
            "",
        )
    ).strip()

    file_type = str(
        article.get(
            "file_type",
            "",
        )
    ).strip()

    if not isinstance(
        article_id,
        int,
    ):
        raise KnowledgeIndexError(
            "The article ID is invalid."
        )

    if not content:
        raise KnowledgeIndexError(
            "The article contains no text to index."
        )

    chunks = split_text_into_chunks(
        content
    )

    if not chunks:
        raise KnowledgeIndexError(
            "No searchable chunks were created."
        )

    try:
        model = get_embedding_model()

        embeddings = model.encode(
            chunks,
            normalize_embeddings=True,
            show_progress_bar=False,
        )

        collection = get_knowledge_collection()

        delete_article_vectors(
            article_id
        )

        chunk_ids = [
            (
                f"article-{article_id}"
                f"-chunk-{index}"
            )
            for index in range(
                len(chunks)
            )
        ]

        metadatas = [
            {
                "article_id": article_id,
                "article_title": title,
                "original_filename": (
                    original_filename
                ),
                "file_type": file_type,
                "chunk_index": index,
                "chunk_count": len(
                    chunks
                ),
            }
            for index in range(
                len(chunks)
            )
        ]

        collection.add(
            ids=chunk_ids,
            documents=chunks,
            embeddings=embeddings.tolist(),
            metadatas=metadatas,
        )

        return len(
            chunks
        )

    except KnowledgeIndexError:
        raise

    except Exception as exc:
        raise KnowledgeIndexError(
            "The knowledge article "
            "could not be indexed."
        ) from exc


def get_vector_count() -> int:
    """
    Return the total number of stored chunks.
    """
    try:
        collection = get_knowledge_collection()

        return collection.count()

    except Exception as exc:
        raise KnowledgeIndexError(
            "The stored vector count "
            "could not be retrieved."
        ) from exc