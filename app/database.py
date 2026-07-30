import json
import sqlite3
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BASE_DIR / "support_copilot.db"


TICKET_SELECT = """
    SELECT
        id,
        customer_name,
        customer_email,
        subject,
        description,
        product,
        contact_method,

        status,
        assigned_agent,

        priority,
        priority_score,
        priority_reason,

        category,
        category_confidence,
        category_reason,

        sentiment,
        sentiment_confidence,

        urgency,
        urgency_confidence,
        sentiment_reason,

        generated_response,
        response_internal_note,
        response_sources,
        response_status,
        response_generated_at,
        response_updated_at,

        created_at,
        updated_at
    FROM tickets
"""


def get_connection() -> sqlite3.Connection:
    """
    Create a SQLite connection with dictionary-style rows.
    """
    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=30,
    )

    connection.row_factory = sqlite3.Row

    connection.execute(
        "PRAGMA foreign_keys = ON"
    )

    return connection


def initialise_database() -> None:
    """
    Create and migrate all application tables.
    """
    with get_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                customer_name TEXT NOT NULL,
                customer_email TEXT NOT NULL,
                subject TEXT NOT NULL,
                description TEXT NOT NULL,
                product TEXT NOT NULL,
                contact_method TEXT NOT NULL,

                status TEXT
                    NOT NULL
                    DEFAULT 'Open',

                assigned_agent TEXT,

                priority TEXT
                    NOT NULL
                    DEFAULT 'Unassigned',

                priority_score INTEGER,
                priority_reason TEXT,

                category TEXT,
                category_confidence REAL,
                category_reason TEXT,

                sentiment TEXT,
                sentiment_confidence REAL,

                urgency TEXT,
                urgency_confidence REAL,
                sentiment_reason TEXT,

                generated_response TEXT,
                response_internal_note TEXT,
                response_sources TEXT,

                response_status TEXT
                    NOT NULL
                    DEFAULT 'Not generated',

                response_generated_at TIMESTAMP,
                response_updated_at TIMESTAMP,

                created_at TIMESTAMP
                    NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                updated_at TIMESTAMP
                    NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS knowledge_articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                title TEXT NOT NULL,
                original_filename TEXT NOT NULL,

                stored_filename TEXT
                    NOT NULL
                    UNIQUE,

                file_type TEXT NOT NULL,
                content TEXT NOT NULL,

                word_count INTEGER
                    NOT NULL
                    DEFAULT 0,

                chunk_count INTEGER
                    NOT NULL
                    DEFAULT 0,

                indexed_at TIMESTAMP,

                created_at TIMESTAMP
                    NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                updated_at TIMESTAMP
                    NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS ticket_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,

                ticket_id INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                event_title TEXT NOT NULL,
                event_description TEXT,

                created_by TEXT
                    NOT NULL
                    DEFAULT 'System',

                created_at TIMESTAMP
                    NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (ticket_id)
                    REFERENCES tickets(id)
                    ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS
                idx_tickets_status
            ON tickets(status);

            CREATE INDEX IF NOT EXISTS
                idx_tickets_priority
            ON tickets(priority);

            CREATE INDEX IF NOT EXISTS
                idx_tickets_category
            ON tickets(category);

            CREATE INDEX IF NOT EXISTS
                idx_tickets_agent
            ON tickets(assigned_agent);

            CREATE INDEX IF NOT EXISTS
                idx_tickets_created
            ON tickets(created_at);

            CREATE INDEX IF NOT EXISTS
                idx_ticket_events_ticket
            ON ticket_events(ticket_id);

            CREATE INDEX IF NOT EXISTS
                idx_ticket_events_created
            ON ticket_events(created_at);
            """
        )

        ticket_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(tickets)"
            ).fetchall()
        }

        ticket_columns_to_add = {
            "priority_score": "INTEGER",
            "priority_reason": "TEXT",
            "category_confidence": "REAL",
            "category_reason": "TEXT",
            "sentiment_confidence": "REAL",
            "urgency_confidence": "REAL",
            "sentiment_reason": "TEXT",
            "assigned_agent": "TEXT",
            "generated_response": "TEXT",
            "response_internal_note": "TEXT",
            "response_sources": "TEXT",
            "response_status": (
                "TEXT NOT NULL DEFAULT 'Not generated'"
            ),
            "response_generated_at": "TIMESTAMP",
            "response_updated_at": "TIMESTAMP",
        }

        for (
            column_name,
            column_type,
        ) in ticket_columns_to_add.items():
            if column_name not in ticket_columns:
                connection.execute(
                    f"""
                    ALTER TABLE tickets
                    ADD COLUMN {column_name} {column_type}
                    """
                )

        knowledge_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(knowledge_articles)"
            ).fetchall()
        }

        knowledge_columns_to_add = {
            "chunk_count": (
                "INTEGER NOT NULL DEFAULT 0"
            ),
            "indexed_at": "TIMESTAMP",
        }

        for (
            column_name,
            column_type,
        ) in knowledge_columns_to_add.items():
            if column_name not in knowledge_columns:
                connection.execute(
                    f"""
                    ALTER TABLE knowledge_articles
                    ADD COLUMN {column_name} {column_type}
                    """
                )


def serialise_sources(
    sources: list[dict] | None,
) -> str:
    """
    Convert response sources into JSON.
    """
    return json.dumps(
        sources or [],
        ensure_ascii=False,
    )


def deserialise_sources(
    value: str | None,
) -> list[dict]:
    """
    Convert stored source JSON into a list.
    """
    if not value:
        return []

    try:
        sources = json.loads(
            value
        )

        if isinstance(sources, list):
            return sources

    except json.JSONDecodeError:
        pass

    return []


def prepare_ticket_row(
    row: sqlite3.Row,
) -> dict[str, Any]:
    """
    Convert a ticket row into a template-ready dictionary.
    """
    ticket = dict(
        row
    )

    ticket["response_sources_list"] = (
        deserialise_sources(
            ticket.get(
                "response_sources"
            )
        )
    )

    return ticket


def create_ticket(
    *,
    customer_name: str,
    customer_email: str,
    subject: str,
    description: str,
    product: str,
    contact_method: str,
) -> int:
    """
    Create a support ticket.
    """
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO tickets (
                customer_name,
                customer_email,
                subject,
                description,
                product,
                contact_method
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                customer_name,
                customer_email,
                subject,
                description,
                product,
                contact_method,
            ),
        )

        ticket_id = cursor.lastrowid

        if ticket_id is None:
            raise RuntimeError(
                "The ticket could not be saved."
            )

        connection.execute(
            """
            INSERT INTO ticket_events (
                ticket_id,
                event_type,
                event_title,
                event_description,
                created_by
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                ticket_id,
                "ticket_created",
                "Ticket created",
                (
                    f"Ticket submitted by "
                    f"{customer_name}."
                ),
                "Customer",
            ),
        )

        return ticket_id


def get_ticket(
    ticket_id: int,
) -> dict[str, Any] | None:
    """
    Retrieve one support ticket.
    """
    with get_connection() as connection:
        row = connection.execute(
            f"""
            {TICKET_SELECT}
            WHERE id = ?
            """,
            (ticket_id,),
        ).fetchone()

    if row is None:
        return None

    return prepare_ticket_row(
        row
    )


def get_all_tickets(
    limit: int = 200,
) -> list[dict[str, Any]]:
    """
    Retrieve recent support tickets.
    """
    safe_limit = max(
        1,
        min(int(limit), 500),
    )

    with get_connection() as connection:
        rows = connection.execute(
            f"""
            {TICKET_SELECT}
            ORDER BY id DESC
            LIMIT ?
            """,
            (safe_limit,),
        ).fetchall()

    return [
        prepare_ticket_row(row)
        for row in rows
    ]


def search_tickets(
    *,
    query: str = "",
    status: str = "",
    priority: str = "",
    category: str = "",
    assigned_agent: str = "",
    sort_by: str = "newest",
    limit: int = 500,
) -> list[dict[str, Any]]:
    """
    Search, filter and sort support tickets.
    """
    conditions: list[str] = []
    parameters: list[Any] = []

    cleaned_query = query.strip()

    if cleaned_query:
        wildcard = f"%{cleaned_query}%"

        conditions.append(
            """
            (
                CAST(id AS TEXT) LIKE ?
                OR customer_name LIKE ?
                OR customer_email LIKE ?
                OR subject LIKE ?
                OR description LIKE ?
                OR product LIKE ?
                OR category LIKE ?
                OR assigned_agent LIKE ?
            )
            """
        )

        parameters.extend(
            [
                wildcard,
                wildcard,
                wildcard,
                wildcard,
                wildcard,
                wildcard,
                wildcard,
                wildcard,
            ]
        )

    if status:
        conditions.append(
            "status = ?"
        )
        parameters.append(
            status
        )

    if priority:
        conditions.append(
            "priority = ?"
        )
        parameters.append(
            priority
        )

    if category:
        conditions.append(
            "category = ?"
        )
        parameters.append(
            category
        )

    if assigned_agent:
        if assigned_agent == "Unassigned":
            conditions.append(
                """
                (
                    assigned_agent IS NULL
                    OR TRIM(assigned_agent) = ''
                )
                """
            )

        else:
            conditions.append(
                "assigned_agent = ?"
            )
            parameters.append(
                assigned_agent
            )

    where_clause = ""

    if conditions:
        where_clause = (
            "WHERE "
            + " AND ".join(
                conditions
            )
        )

    sort_options = {
        "newest": "id DESC",
        "oldest": "id ASC",
        "priority_high": (
            """
            CASE priority
                WHEN 'Critical' THEN 1
                WHEN 'High' THEN 2
                WHEN 'Medium' THEN 3
                WHEN 'Low' THEN 4
                ELSE 5
            END,
            priority_score DESC,
            id DESC
            """
        ),
        "priority_low": (
            """
            CASE priority
                WHEN 'Low' THEN 1
                WHEN 'Medium' THEN 2
                WHEN 'High' THEN 3
                WHEN 'Critical' THEN 4
                ELSE 5
            END,
            priority_score ASC,
            id DESC
            """
        ),
        "customer": (
            "customer_name COLLATE NOCASE ASC"
        ),
        "status": (
            "status COLLATE NOCASE ASC, id DESC"
        ),
    }

    order_clause = sort_options.get(
        sort_by,
        sort_options["newest"],
    )

    safe_limit = max(
        1,
        min(int(limit), 1000),
    )

    parameters.append(
        safe_limit
    )

    with get_connection() as connection:
        rows = connection.execute(
            f"""
            {TICKET_SELECT}
            {where_clause}
            ORDER BY {order_clause}
            LIMIT ?
            """,
            parameters,
        ).fetchall()

    return [
        prepare_ticket_row(row)
        for row in rows
    ]


def add_ticket_event(
    *,
    ticket_id: int,
    event_type: str,
    event_title: str,
    event_description: str = "",
    created_by: str = "System",
) -> int:
    """
    Add an entry to the ticket activity timeline.
    """
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO ticket_events (
                ticket_id,
                event_type,
                event_title,
                event_description,
                created_by
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                ticket_id,
                event_type,
                event_title,
                event_description,
                created_by,
            ),
        )

        event_id = cursor.lastrowid

        if event_id is None:
            raise RuntimeError(
                "The timeline event could not be saved."
            )

        return event_id


def get_ticket_events(
    ticket_id: int,
) -> list[dict[str, Any]]:
    """
    Retrieve the activity timeline for a ticket.
    """
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                id,
                ticket_id,
                event_type,
                event_title,
                event_description,
                created_by,
                created_at
            FROM ticket_events
            WHERE ticket_id = ?
            ORDER BY id DESC
            """,
            (ticket_id,),
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]


def add_ticket_note(
    *,
    ticket_id: int,
    note: str,
    created_by: str,
) -> int:
    """
    Add an internal agent note to the timeline.
    """
    return add_ticket_event(
        ticket_id=ticket_id,
        event_type="internal_note",
        event_title="Internal note added",
        event_description=note,
        created_by=created_by,
    )


def update_ticket_category(
    *,
    ticket_id: int,
    category: str,
    confidence: float,
    reason: str,
) -> bool:
    """
    Save the AI category classification.
    """
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE tickets
            SET
                category = ?,
                category_confidence = ?,
                category_reason = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                category,
                confidence,
                reason,
                ticket_id,
            ),
        )

    if cursor.rowcount <= 0:
        return False

    add_ticket_event(
        ticket_id=ticket_id,
        event_type="classification",
        event_title="Ticket classified",
        event_description=(
            f"Category set to {category} with "
            f"{round(confidence * 100, 1)}% confidence."
        ),
    )

    return True


def update_ticket_sentiment(
    *,
    ticket_id: int,
    sentiment: str,
    sentiment_confidence: float,
    urgency: str,
    urgency_confidence: float,
    reason: str,
) -> bool:
    """
    Save sentiment and urgency analysis.
    """
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE tickets
            SET
                sentiment = ?,
                sentiment_confidence = ?,
                urgency = ?,
                urgency_confidence = ?,
                sentiment_reason = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                sentiment,
                sentiment_confidence,
                urgency,
                urgency_confidence,
                reason,
                ticket_id,
            ),
        )

    if cursor.rowcount <= 0:
        return False

    add_ticket_event(
        ticket_id=ticket_id,
        event_type="sentiment",
        event_title="Customer tone analysed",
        event_description=(
            f"Sentiment: {sentiment}. "
            f"Urgency: {urgency}."
        ),
    )

    return True


def update_ticket_priority(
    *,
    ticket_id: int,
    priority: str,
    score: int,
    reason: str,
) -> bool:
    """
    Save the calculated ticket priority.
    """
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE tickets
            SET
                priority = ?,
                priority_score = ?,
                priority_reason = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                priority,
                score,
                reason,
                ticket_id,
            ),
        )

    if cursor.rowcount <= 0:
        return False

    add_ticket_event(
        ticket_id=ticket_id,
        event_type="priority",
        event_title="Priority calculated",
        event_description=(
            f"Priority set to {priority} "
            f"with a score of {score}/100."
        ),
    )

    return True


def save_generated_response(
    *,
    ticket_id: int,
    response_text: str,
    internal_note: str,
    sources: list[dict],
) -> bool:
    """
    Save a newly generated response.
    """
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE tickets
            SET
                generated_response = ?,
                response_internal_note = ?,
                response_sources = ?,
                response_status = 'Draft',
                response_generated_at = CURRENT_TIMESTAMP,
                response_updated_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                response_text,
                internal_note,
                serialise_sources(
                    sources
                ),
                ticket_id,
            ),
        )

    if cursor.rowcount <= 0:
        return False

    add_ticket_event(
        ticket_id=ticket_id,
        event_type="response_generated",
        event_title="Grounded response generated",
        event_description=(
            "A knowledge-grounded customer response "
            "was generated and saved as a draft."
        ),
    )

    return True


def update_ticket_response(
    *,
    ticket_id: int,
    response_text: str,
    internal_note: str,
    response_status: str,
) -> bool:
    """
    Save an edited or approved response.
    """
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE tickets
            SET
                generated_response = ?,
                response_internal_note = ?,
                response_status = ?,
                response_updated_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                response_text,
                internal_note,
                response_status,
                ticket_id,
            ),
        )

    if cursor.rowcount <= 0:
        return False

    add_ticket_event(
        ticket_id=ticket_id,
        event_type="response_updated",
        event_title="Customer response updated",
        event_description=(
            f"Response saved with status "
            f"{response_status}."
        ),
        created_by="Support agent",
    )

    return True


def update_ticket_workflow(
    *,
    ticket_id: int,
    status: str,
    assigned_agent: str,
) -> bool:
    """
    Update assignment and ticket status.
    """
    with get_connection() as connection:
        previous = connection.execute(
            """
            SELECT
                status,
                assigned_agent
            FROM tickets
            WHERE id = ?
            """,
            (ticket_id,),
        ).fetchone()

        if previous is None:
            return False

        cursor = connection.execute(
            """
            UPDATE tickets
            SET
                status = ?,
                assigned_agent = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                status,
                assigned_agent or None,
                ticket_id,
            ),
        )

    if cursor.rowcount <= 0:
        return False

    previous_agent = (
        previous["assigned_agent"]
        or "Unassigned"
    )

    current_agent = (
        assigned_agent
        or "Unassigned"
    )

    add_ticket_event(
        ticket_id=ticket_id,
        event_type="workflow",
        event_title="Ticket workflow updated",
        event_description=(
            f"Status changed from "
            f"{previous['status']} to {status}. "
            f"Assignment changed from "
            f"{previous_agent} to {current_agent}."
        ),
        created_by="Support agent",
    )

    return True


def create_knowledge_article(
    *,
    title: str,
    original_filename: str,
    stored_filename: str,
    file_type: str,
    content: str,
    word_count: int,
) -> int:
    """
    Save a knowledge-base article.
    """
    with get_connection() as connection:
        cursor = connection.execute(
            """
            INSERT INTO knowledge_articles (
                title,
                original_filename,
                stored_filename,
                file_type,
                content,
                word_count
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                title,
                original_filename,
                stored_filename,
                file_type,
                content,
                word_count,
            ),
        )

        article_id = cursor.lastrowid

        if article_id is None:
            raise RuntimeError(
                "The knowledge article could not be saved."
            )

        return article_id


def get_all_knowledge_articles() -> list[dict[str, Any]]:
    """
    Retrieve all knowledge-base articles.
    """
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                id,
                title,
                original_filename,
                stored_filename,
                file_type,
                word_count,
                chunk_count,
                indexed_at,
                created_at,
                updated_at
            FROM knowledge_articles
            ORDER BY id DESC
            """
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]


def get_knowledge_article(
    article_id: int,
) -> dict[str, Any] | None:
    """
    Retrieve one knowledge-base article.
    """
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                id,
                title,
                original_filename,
                stored_filename,
                file_type,
                content,
                word_count,
                chunk_count,
                indexed_at,
                created_at,
                updated_at
            FROM knowledge_articles
            WHERE id = ?
            """,
            (article_id,),
        ).fetchone()

    if row is None:
        return None

    return dict(row)


def update_knowledge_index_status(
    *,
    article_id: int,
    chunk_count: int,
) -> bool:
    """
    Save article indexing information.
    """
    with get_connection() as connection:
        cursor = connection.execute(
            """
            UPDATE knowledge_articles
            SET
                chunk_count = ?,
                indexed_at = CURRENT_TIMESTAMP,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                max(
                    0,
                    int(chunk_count),
                ),
                article_id,
            ),
        )

        return cursor.rowcount > 0


def delete_knowledge_article(
    article_id: int,
) -> bool:
    """
    Delete one knowledge-base article.
    """
    with get_connection() as connection:
        cursor = connection.execute(
            """
            DELETE FROM knowledge_articles
            WHERE id = ?
            """,
            (article_id,),
        )

        return cursor.rowcount > 0


def get_analytics_summary() -> dict[str, Any]:
    """
    Return high-level ticket analytics.
    """
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT
                COUNT(*) AS total_tickets,

                SUM(
                    CASE
                        WHEN status NOT IN (
                            'Resolved',
                            'Closed'
                        )
                        THEN 1
                        ELSE 0
                    END
                ) AS active_tickets,

                SUM(
                    CASE
                        WHEN status = 'Resolved'
                        THEN 1
                        ELSE 0
                    END
                ) AS resolved_tickets,

                SUM(
                    CASE
                        WHEN priority IN (
                            'High',
                            'Critical'
                        )
                        THEN 1
                        ELSE 0
                    END
                ) AS high_priority_tickets,

                SUM(
                    CASE
                        WHEN response_status = 'Approved'
                        THEN 1
                        ELSE 0
                    END
                ) AS approved_responses,

                AVG(priority_score)
                    AS average_priority_score
            FROM tickets
            """
        ).fetchone()

    summary = dict(
        row
    )

    summary["average_priority_score"] = round(
        summary.get(
            "average_priority_score"
        )
        or 0,
        1,
    )

    return summary


def get_ticket_counts_by_field(
    field_name: str,
) -> list[dict[str, Any]]:
    """
    Return grouped ticket counts for an approved field.
    """
    allowed_fields = {
        "status",
        "priority",
        "category",
        "assigned_agent",
        "product",
        "sentiment",
        "urgency",
    }

    if field_name not in allowed_fields:
        raise ValueError(
            "Unsupported analytics field."
        )

    display_expression = (
        f"""
        COALESCE(
            NULLIF(
                TRIM({field_name}),
                ''
            ),
            'Unassigned'
        )
        """
    )

    with get_connection() as connection:
        rows = connection.execute(
            f"""
            SELECT
                {display_expression} AS label,
                COUNT(*) AS count
            FROM tickets
            GROUP BY {display_expression}
            ORDER BY count DESC, label ASC
            """
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]


def get_daily_ticket_counts(
    days: int = 14,
) -> list[dict[str, Any]]:
    """
    Return ticket creation counts for recent days.
    """
    safe_days = max(
        1,
        min(int(days), 90),
    )

    modifier = (
        f"-{safe_days - 1} days"
    )

    with get_connection() as connection:
        rows = connection.execute(
            """
            WITH RECURSIVE calendar(day) AS (
                SELECT DATE(
                    'now',
                    ?
                )

                UNION ALL

                SELECT DATE(
                    day,
                    '+1 day'
                )
                FROM calendar
                WHERE day < DATE('now')
            )

            SELECT
                calendar.day AS date,
                COUNT(tickets.id) AS count
            FROM calendar
            LEFT JOIN tickets
                ON DATE(tickets.created_at)
                = calendar.day
            GROUP BY calendar.day
            ORDER BY calendar.day ASC
            """,
            (modifier,),
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]


def get_agent_performance() -> list[dict[str, Any]]:
    """
    Return ticket totals grouped by assigned agent.
    """
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT
                COALESCE(
                    NULLIF(
                        TRIM(assigned_agent),
                        ''
                    ),
                    'Unassigned'
                ) AS agent,

                COUNT(*) AS total,

                SUM(
                    CASE
                        WHEN status IN (
                            'Resolved',
                            'Closed'
                        )
                        THEN 1
                        ELSE 0
                    END
                ) AS completed,

                SUM(
                    CASE
                        WHEN status NOT IN (
                            'Resolved',
                            'Closed'
                        )
                        THEN 1
                        ELSE 0
                    END
                ) AS active
            FROM tickets
            GROUP BY
                COALESCE(
                    NULLIF(
                        TRIM(assigned_agent),
                        ''
                    ),
                    'Unassigned'
                )
            ORDER BY total DESC, agent ASC
            """
        ).fetchall()

    return [
        dict(row)
        for row in rows
    ]