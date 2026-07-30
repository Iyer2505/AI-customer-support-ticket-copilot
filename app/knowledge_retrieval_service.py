from dataclasses import dataclass
from typing import Any

from app.knowledge_index_service import (
    KnowledgeIndexError,
    get_embedding_model,
    get_knowledge_collection,
)


DEFAULT_RESULT_LIMIT = 4
MAX_RESULT_LIMIT = 10


@dataclass(frozen=True)
class RetrievedKnowledge:
    """
    One knowledge-base search result.
    """

    chunk_id: str
    article_id: int
    article_title: str
    original_filename: str
    file_type: str
    chunk_index: int
    content: str
    distance: float
    similarity: float


class KnowledgeRetrievalError(Exception):
    """
    Raised when semantic retrieval cannot be completed.
    """


def build_ticket_search_query(
    *,
    subject: str,
    description: str,
    product: str,
    category: str | None = None,
) -> str:
    """
    Build a semantic-search query from ticket data.
    """
    cleaned_subject = subject.strip()
    cleaned_description = description.strip()
    cleaned_product = product.strip()
    cleaned_category = (
        category.strip()
        if category
        else ""
    )

    if not cleaned_subject:
        raise KnowledgeRetrievalError(
            "The ticket subject is missing."
        )

    if not cleaned_description:
        raise KnowledgeRetrievalError(
            "The ticket description is missing."
        )

    query_parts = [
        f"Support issue: {cleaned_subject}",
        f"Product or service: {cleaned_product}",
        f"Customer description: {cleaned_description}",
    ]

    if cleaned_category:
        query_parts.append(
            f"Support category: {cleaned_category}"
        )

    return "\n".join(query_parts)


def normalise_result_limit(
    result_limit: int,
) -> int:
    """
    Keep the retrieval limit within safe bounds.
    """
    return max(
        1,
        min(
            int(result_limit),
            MAX_RESULT_LIMIT,
        ),
    )


def cosine_distance_to_similarity(
    distance: float,
) -> float:
    """
    Convert Chroma cosine distance to a 0–1
    similarity value for display.

    Cosine distance is treated as 1 - similarity.
    """
    similarity = 1.0 - float(distance)

    return max(
        0.0,
        min(similarity, 1.0),
    )


def first_result_list(
    value: Any,
) -> list:
    """
    Return the first result group from Chroma's
    batch-shaped response.
    """
    if not value:
        return []

    if not isinstance(
        value,
        list,
    ):
        return []

    first_item = value[0]

    if not isinstance(
        first_item,
        list,
    ):
        return []

    return first_item


def search_knowledge_base(
    *,
    query: str,
    result_limit: int = DEFAULT_RESULT_LIMIT,
) -> list[RetrievedKnowledge]:
    """
    Search indexed knowledge chunks semantically.
    """
    cleaned_query = query.strip()

    if not cleaned_query:
        raise KnowledgeRetrievalError(
            "The knowledge search query is empty."
        )

    safe_limit = normalise_result_limit(
        result_limit
    )

    try:
        model = get_embedding_model()
        collection = get_knowledge_collection()

        stored_vector_count = collection.count()

        if stored_vector_count <= 0:
            return []

        actual_limit = min(
            safe_limit,
            stored_vector_count,
        )

        # Use the same model and normalisation settings
        # that were used when indexing the documents.
        query_embedding = model.encode(
            cleaned_query,
            normalize_embeddings=True,
            show_progress_bar=False,
        )

        result = collection.query(
            query_embeddings=[
                query_embedding.tolist()
            ],
            n_results=actual_limit,
            include=[
                "documents",
                "metadatas",
                "distances",
            ],
        )

    except KnowledgeIndexError as exc:
        raise KnowledgeRetrievalError(
            str(exc)
        ) from exc

    except Exception as exc:
        raise KnowledgeRetrievalError(
            "The knowledge base could not be searched."
        ) from exc

    result_ids = first_result_list(
        result.get("ids")
    )

    documents = first_result_list(
        result.get("documents")
    )

    metadatas = first_result_list(
        result.get("metadatas")
    )

    distances = first_result_list(
        result.get("distances")
    )

    retrieved_results: list[
        RetrievedKnowledge
    ] = []

    for index, chunk_id in enumerate(
        result_ids
    ):
        document = (
            documents[index]
            if index < len(documents)
            else ""
        )

        metadata = (
            metadatas[index]
            if index < len(metadatas)
            and metadatas[index]
            else {}
        )

        distance = (
            float(distances[index])
            if index < len(distances)
            else 1.0
        )

        retrieved_results.append(
            RetrievedKnowledge(
                chunk_id=str(chunk_id),
                article_id=int(
                    metadata.get(
                        "article_id",
                        0,
                    )
                ),
                article_title=str(
                    metadata.get(
                        "article_title",
                        "Untitled article",
                    )
                ),
                original_filename=str(
                    metadata.get(
                        "original_filename",
                        "",
                    )
                ),
                file_type=str(
                    metadata.get(
                        "file_type",
                        "",
                    )
                ),
                chunk_index=int(
                    metadata.get(
                        "chunk_index",
                        index,
                    )
                ),
                content=str(
                    document or ""
                ).strip(),
                distance=distance,
                similarity=(
                    cosine_distance_to_similarity(
                        distance
                    )
                ),
            )
        )

    return retrieved_results


def retrieve_for_ticket(
    *,
    subject: str,
    description: str,
    product: str,
    category: str | None,
    result_limit: int = DEFAULT_RESULT_LIMIT,
) -> tuple[str, list[RetrievedKnowledge]]:
    """
    Build a ticket query and retrieve knowledge.
    """
    query = build_ticket_search_query(
        subject=subject,
        description=description,
        product=product,
        category=category,
    )

    results = search_knowledge_base(
        query=query,
        result_limit=result_limit,
    )

    return query, results