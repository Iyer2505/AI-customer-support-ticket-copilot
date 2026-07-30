from app.knowledge_index_service import (
    split_text_into_chunks,
)
from app.priority_service import (
    calculate_ticket_priority,
)


def test_short_text_creates_one_chunk():
    chunks = split_text_into_chunks(
        "one two three",
        chunk_size=10,
        overlap=2,
    )

    assert chunks == [
        "one two three"
    ]


def test_text_chunk_overlap():
    chunks = split_text_into_chunks(
        "one two three four five",
        chunk_size=3,
        overlap=1,
    )

    assert chunks == [
        "one two three",
        "three four five",
    ]


def test_priority_calculation():
    result = calculate_ticket_priority(
        urgency="High",
        urgency_confidence=0.85,
        sentiment="Frustrated",
        sentiment_confidence=0.90,
        category="Subscription",
    )

    assert result.priority == "High"
    assert result.score == 64