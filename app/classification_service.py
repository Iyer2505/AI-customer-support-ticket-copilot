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
from pydantic import (
    BaseModel,
    Field,
)


load_dotenv(override=True)

DEFAULT_MODEL = "gpt-5-mini"


class TicketCategory(StrEnum):
    """
    Categories that can be assigned to a support ticket.
    """

    ACCOUNT_ACCESS = "Account Access"
    BILLING_AND_PAYMENTS = "Billing and Payments"
    TECHNICAL_ISSUE = "Technical Issue"
    SUBSCRIPTION = "Subscription"
    FEATURE_REQUEST = "Feature Request"
    BUG_REPORT = "Bug Report"
    REFUND_OR_CANCELLATION = "Refund or Cancellation"
    GENERAL_ENQUIRY = "General Enquiry"
    OTHER = "Other"


class TicketClassification(BaseModel):
    """
    Structured category-classification result.
    """

    category: TicketCategory

    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description=(
            "Confidence in the selected category, "
            "between 0 and 1."
        ),
    )

    reason: str = Field(
        min_length=1,
        max_length=500,
        description=(
            "A concise explanation based only on "
            "the submitted ticket."
        ),
    )


class ClassificationServiceError(Exception):
    """
    Raised when ticket classification cannot be completed.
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
        raise ClassificationServiceError(
            "OPENAI_API_KEY is missing from the .env file."
        )

    return OpenAI(
        api_key=api_key
    )


def classify_ticket(
    *,
    subject: str,
    description: str,
    product: str,
) -> TicketClassification:
    """
    Classify one customer support ticket.
    """
    cleaned_subject = subject.strip()
    cleaned_description = description.strip()
    cleaned_product = product.strip()

    if not cleaned_subject:
        raise ClassificationServiceError(
            "The ticket subject is missing."
        )

    if not cleaned_description:
        raise ClassificationServiceError(
            "The ticket description is missing."
        )

    model_name = os.getenv(
        "OPENAI_MODEL",
        DEFAULT_MODEL,
    ).strip() or DEFAULT_MODEL

    instructions = """
You classify customer support tickets.

Choose exactly one category from the supplied category list.

Classification guidance:

- Account Access:
  Login, password, authentication, locked account,
  profile access or account verification.

- Billing and Payments:
  Charges, invoices, card payments, payment failures,
  duplicate payments or incorrect billing.

- Technical Issue:
  General product or platform malfunction that is
  not clearly a confirmed software bug.

- Subscription:
  Plan activation, plan level, renewals, upgrades,
  downgrades or subscription availability.

- Feature Request:
  A customer asks for a new capability or improvement.

- Bug Report:
  Reproducible unexpected software behaviour,
  application errors or broken functionality.

- Refund or Cancellation:
  Refunds, cancellations, termination or money-back requests.

- General Enquiry:
  Requests for information or assistance that do not
  describe a specific fault.

- Other:
  Use only when no other category reasonably applies.

Base the classification only on the ticket supplied.
Do not invent customer details or technical facts.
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
            text_format=TicketClassification,
            store=False,
        )

    except AuthenticationError as exc:
        raise ClassificationServiceError(
            "The OpenAI API key is invalid."
        ) from exc

    except RateLimitError as exc:
        raise ClassificationServiceError(
            "The OpenAI API limit was reached. "
            "Check your billing or rate limits."
        ) from exc

    except APIConnectionError as exc:
        raise ClassificationServiceError(
            "The application could not connect to OpenAI."
        ) from exc

    except APIError as exc:
        raise ClassificationServiceError(
            "OpenAI could not classify the ticket."
        ) from exc

    except Exception as exc:
        raise ClassificationServiceError(
            "The classification result could not be processed."
        ) from exc

    classification = response.output_parsed

    if classification is None:
        raise ClassificationServiceError(
            "The model returned no classification."
        )

    return classification