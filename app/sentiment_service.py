import os
from enum import StrEnum

from dotenv import load_dotenv
from openai import (
    APIConnectionError,
    APIError,
    AuthenticationError,
    OpenAI,
    RateLimitError,
)
from pydantic import BaseModel, Field


load_dotenv(override=True)

DEFAULT_MODEL = "gpt-5-mini"


class CustomerSentiment(StrEnum):
    """
    Supported customer sentiment labels.
    """

    POSITIVE = "Positive"
    NEUTRAL = "Neutral"
    FRUSTRATED = "Frustrated"
    ANGRY = "Angry"


class TicketUrgency(StrEnum):
    """
    Supported ticket urgency levels.
    """

    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


class TicketSentimentAnalysis(BaseModel):
    """
    Structured sentiment and urgency result.
    """

    sentiment: CustomerSentiment

    sentiment_confidence: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "Confidence in the sentiment label "
            "between 0 and 1."
        ),
    )

    urgency: TicketUrgency

    urgency_confidence: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "Confidence in the urgency label "
            "between 0 and 1."
        ),
    )

    reason: str = Field(
        min_length=1,
        max_length=600,
        description=(
            "A concise explanation grounded only "
            "in the supplied support ticket."
        ),
    )


class SentimentServiceError(Exception):
    """
    Raised when sentiment analysis cannot be completed.
    """


def get_openai_client() -> OpenAI:
    """
    Create an authenticated OpenAI client.
    """
    api_key = os.getenv(
        "OPENAI_API_KEY",
        "",
    ).strip()

    if not api_key:
        raise SentimentServiceError(
            "OPENAI_API_KEY is missing from the .env file."
        )

    return OpenAI(
        api_key=api_key
    )


def analyse_ticket_sentiment(
    *,
    subject: str,
    description: str,
    product: str,
) -> TicketSentimentAnalysis:
    """
    Analyse customer sentiment and ticket urgency.
    """
    cleaned_subject = subject.strip()
    cleaned_description = description.strip()
    cleaned_product = product.strip()

    if not cleaned_subject:
        raise SentimentServiceError(
            "The ticket subject is missing."
        )

    if not cleaned_description:
        raise SentimentServiceError(
            "The ticket description is missing."
        )

    model_name = os.getenv(
        "OPENAI_MODEL",
        DEFAULT_MODEL,
    ).strip() or DEFAULT_MODEL

    instructions = """
You analyse customer support tickets.

Return one sentiment label and one urgency label.

Sentiment guidance:

- Positive:
  The customer expresses satisfaction, gratitude,
  approval or a clearly positive attitude.

- Neutral:
  The customer communicates the issue factually
  without meaningful frustration or anger.

- Frustrated:
  The customer shows disappointment, inconvenience,
  repeated difficulty or dissatisfaction.

- Angry:
  The customer uses strongly hostile, threatening,
  highly emotional or aggressive language.

Urgency guidance:

- Low:
  General questions, suggestions or minor issues
  with little immediate customer impact.

- Medium:
  A standard support problem requiring attention,
  but the customer can still use most services.

- High:
  Important functionality is unavailable, payment
  has failed, access is blocked or business use is
  significantly affected.

- Critical:
  Severe security exposure, widespread outage,
  data loss, immediate safety issue or total
  business-critical service failure.

Do not assume an issue is critical merely because
the customer sounds angry.

Urgency must be based primarily on customer impact,
time sensitivity and operational risk.

Use only the information contained in the ticket.
Do not invent technical details or customer impact.
Keep the reason concise.
""".strip()

    ticket_input = f"""
Ticket subject:
{cleaned_subject}

Product or service:
{cleaned_product}

Ticket description:
{cleaned_description}
""".strip()

    try:
        client = get_openai_client()

        response = client.responses.parse(
            model=model_name,
            instructions=instructions,
            input=ticket_input,
            text_format=TicketSentimentAnalysis,
            store=False,
        )

    except AuthenticationError as exc:
        raise SentimentServiceError(
            "The OpenAI API key is invalid."
        ) from exc

    except RateLimitError as exc:
        raise SentimentServiceError(
            "The OpenAI API limit was reached. "
            "Check your billing or rate limits."
        ) from exc

    except APIConnectionError as exc:
        raise SentimentServiceError(
            "The application could not connect to OpenAI."
        ) from exc

    except APIError as exc:
        raise SentimentServiceError(
            "OpenAI could not analyse the ticket."
        ) from exc

    except Exception as exc:
        raise SentimentServiceError(
            "The sentiment result could not be processed."
        ) from exc

    analysis = response.output_parsed

    if analysis is None:
        raise SentimentServiceError(
            "The model returned no sentiment analysis."
        )

    return analysis