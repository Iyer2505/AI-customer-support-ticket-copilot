import json
import os
from dataclasses import dataclass

from openai import OpenAI

from app.knowledge_retrieval_service import (
    RetrievedKnowledge,
)


DEFAULT_MODEL = "gpt-5-mini"


class ResponseGenerationError(Exception):
    """
    Raised when a grounded response cannot be generated.
    """


@dataclass(frozen=True)
class GeneratedSupportResponse:
    """
    Generated customer-support response.
    """

    response_text: str
    internal_note: str
    source_article_ids: list[int]
    source_titles: list[str]


def get_openai_client() -> OpenAI:
    """
    Create the OpenAI client.
    """
    api_key = os.getenv(
        "OPENAI_API_KEY",
        "",
    ).strip()

    if not api_key:
        raise ResponseGenerationError(
            "OPENAI_API_KEY is missing from the .env file."
        )

    return OpenAI(
        api_key=api_key
    )


def prepare_knowledge_context(
    retrieved_chunks: list[RetrievedKnowledge],
) -> tuple[str, list[int], list[str]]:
    """
    Convert retrieved knowledge into grounded context.
    """
    context_sections: list[str] = []
    article_ids: list[int] = []
    article_titles: list[str] = []

    for result_number, result in enumerate(
        retrieved_chunks,
        start=1,
    ):
        if not result.content.strip():
            continue

        context_sections.append(
            "\n".join(
                [
                    f"Source {result_number}",
                    f"Article ID: {result.article_id}",
                    f"Title: {result.article_title}",
                    f"Filename: {result.original_filename}",
                    (
                        f"Similarity: "
                        f"{round(result.similarity * 100, 1)}%"
                    ),
                    "Content:",
                    result.content.strip(),
                ]
            )
        )

        if (
            result.article_id
            and result.article_id not in article_ids
        ):
            article_ids.append(
                result.article_id
            )

        if (
            result.article_title
            and result.article_title not in article_titles
        ):
            article_titles.append(
                result.article_title
            )

    return (
        "\n\n---\n\n".join(
            context_sections
        ),
        article_ids,
        article_titles,
    )


def generate_grounded_support_response(
    *,
    ticket: dict,
    retrieved_chunks: list[RetrievedKnowledge],
) -> GeneratedSupportResponse:
    """
    Generate a response grounded in retrieved documentation.
    """
    if not retrieved_chunks:
        raise ResponseGenerationError(
            "No knowledge-base results were retrieved. "
            "Retrieve relevant documentation first."
        )

    relevant_chunks = [
        result
        for result in retrieved_chunks
        if result.similarity >= 0.25
    ]

    if not relevant_chunks:
        raise ResponseGenerationError(
            "The retrieved knowledge is not relevant enough "
            "to generate a grounded response."
        )

    (
        knowledge_context,
        article_ids,
        article_titles,
    ) = prepare_knowledge_context(
        relevant_chunks
    )

    system_prompt = """
You are an expert customer-support agent.

Generate a professional customer response using only the supplied
support ticket and knowledge-base context.

Rules:
1. Do not invent policies, actions, refunds, deadlines or technical facts.
2. Use the retrieved documentation as the factual source.
3. Acknowledge the customer's concern.
4. Give clear, practical next steps.
5. Keep the tone professional, calm and empathetic.
6. Do not mention embeddings, semantic search, AI, vector databases,
   internal confidence scores or hidden reasoning.
7. If the documentation does not fully resolve the issue, explain what
   must be checked or escalated.
8. Return valid JSON only.

Required JSON structure:
{
  "response_text": "customer-facing response",
  "internal_note": "brief note for the support agent"
}
""".strip()

    user_prompt = f"""
SUPPORT TICKET

Ticket ID:
{ticket.get("id")}

Customer:
{ticket.get("customer_name")}

Subject:
{ticket.get("subject")}

Product:
{ticket.get("product")}

Description:
{ticket.get("description")}

Category:
{ticket.get("category") or "Not classified"}

Sentiment:
{ticket.get("sentiment") or "Not analysed"}

Urgency:
{ticket.get("urgency") or "Not analysed"}

Priority:
{ticket.get("priority") or "Unassigned"}

KNOWLEDGE-BASE CONTEXT

{knowledge_context}
""".strip()

    model_name = os.getenv(
        "OPENAI_MODEL",
        DEFAULT_MODEL,
    ).strip() or DEFAULT_MODEL

    try:
        client = get_openai_client()

        completion = client.chat.completions.create(
            model=model_name,
            response_format={
                "type": "json_object"
            },
            messages=[
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": user_prompt,
                },
            ],
        )

        content = completion.choices[0].message.content

        if not content:
            raise ResponseGenerationError(
                "The AI model returned an empty response."
            )

        parsed = json.loads(
            content
        )

        response_text = str(
            parsed.get(
                "response_text",
                "",
            )
        ).strip()

        internal_note = str(
            parsed.get(
                "internal_note",
                "",
            )
        ).strip()

        if not response_text:
            raise ResponseGenerationError(
                "The generated customer response was empty."
            )

        return GeneratedSupportResponse(
            response_text=response_text,
            internal_note=internal_note,
            source_article_ids=article_ids,
            source_titles=article_titles,
        )

    except ResponseGenerationError:
        raise

    except json.JSONDecodeError as exc:
        raise ResponseGenerationError(
            "The AI model returned an invalid response format."
        ) from exc

    except Exception as exc:
        raise ResponseGenerationError(
            "The grounded support response could not be generated."
        ) from exc