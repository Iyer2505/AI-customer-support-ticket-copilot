from dataclasses import dataclass


@dataclass(frozen=True)
class PriorityResult:
    """
    Calculated ticket priority result.
    """

    priority: str
    score: int
    reason: str


URGENCY_SCORES = {
    "Low": 10,
    "Medium": 30,
    "High": 55,
    "Critical": 80,
}

SENTIMENT_SCORES = {
    "Positive": 0,
    "Neutral": 5,
    "Frustrated": 12,
    "Angry": 20,
}

CATEGORY_SCORES = {
    "Account Access": 10,
    "Billing and Payments": 8,
    "Technical Issue": 8,
    "Subscription": 6,
    "Feature Request": 0,
    "Bug Report": 10,
    "Refund or Cancellation": 5,
    "General Enquiry": 0,
    "Other": 2,
}


class PriorityServiceError(Exception):
    """
    Raised when priority cannot be calculated.
    """


def determine_priority(
    score: int,
) -> str:
    """
    Convert a numerical score into a priority label.
    """
    if score >= 85:
        return "Critical"

    if score >= 60:
        return "High"

    if score >= 30:
        return "Medium"

    return "Low"


def calculate_ticket_priority(
    *,
    urgency: str | None,
    urgency_confidence: float | None,
    sentiment: str | None,
    sentiment_confidence: float | None,
    category: str | None,
) -> PriorityResult:
    """
    Calculate a transparent support-ticket priority.
    """
    if not urgency:
        raise PriorityServiceError(
            "Analyse sentiment and urgency before calculating priority."
        )

    if urgency not in URGENCY_SCORES:
        raise PriorityServiceError(
            "The saved urgency value is not supported."
        )

    urgency_score = URGENCY_SCORES[urgency]

    sentiment_score = SENTIMENT_SCORES.get(
        sentiment or "Neutral",
        5,
    )

    category_score = CATEGORY_SCORES.get(
        category or "Other",
        2,
    )

    urgency_confidence_value = (
        urgency_confidence
        if urgency_confidence is not None
        else 1.0
    )

    sentiment_confidence_value = (
        sentiment_confidence
        if sentiment_confidence is not None
        else 1.0
    )

    adjusted_urgency_score = round(
        urgency_score * urgency_confidence_value
    )

    adjusted_sentiment_score = round(
        sentiment_score * sentiment_confidence_value
    )

    total_score = (
        adjusted_urgency_score
        + adjusted_sentiment_score
        + category_score
    )

    total_score = max(
        0,
        min(total_score, 100),
    )

    priority = determine_priority(
        total_score
    )

    reason = (
        f"Urgency contributed {adjusted_urgency_score} points "
        f"from a {urgency} rating. "
        f"Customer sentiment contributed "
        f"{adjusted_sentiment_score} points "
        f"from a {sentiment or 'Neutral'} rating. "
        f"The {category or 'Other'} category contributed "
        f"{category_score} points. "
        f"The final score is {total_score} out of 100."
    )

    return PriorityResult(
        priority=priority,
        score=total_score,
        reason=reason,
    )