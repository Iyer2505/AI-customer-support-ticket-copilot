import csv
import io
import os

from dotenv import load_dotenv
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    make_response,
    redirect,
    render_template,
    request,
    url_for,
)

from app.classification_service import (
    ClassificationServiceError,
    classify_ticket,
)
from app.database import (
    add_ticket_note,
    create_knowledge_article,
    create_ticket,
    delete_knowledge_article,
    get_agent_performance,
    get_all_knowledge_articles,
    get_analytics_summary,
    get_daily_ticket_counts,
    get_knowledge_article,
    get_ticket,
    get_ticket_counts_by_field,
    get_ticket_events,
    initialise_database,
    save_generated_response,
    search_tickets,
    update_knowledge_index_status,
    update_ticket_category,
    update_ticket_priority,
    update_ticket_response,
    update_ticket_sentiment,
    update_ticket_workflow,
)
from app.knowledge_index_service import (
    KnowledgeIndexError,
    delete_article_vectors,
    get_vector_count,
    index_knowledge_article,
)
from app.knowledge_retrieval_service import (
    KnowledgeRetrievalError,
    retrieve_for_ticket,
)
from app.knowledge_service import (
    KnowledgeBaseError,
    delete_stored_file,
    process_knowledge_file,
)
from app.priority_service import (
    PriorityServiceError,
    calculate_ticket_priority,
)
from app.response_service import (
    ResponseGenerationError,
    generate_grounded_support_response,
)
from app.sentiment_service import (
    SentimentServiceError,
    analyse_ticket_sentiment,
)


load_dotenv()

app = Flask(__name__)

app.config["SECRET_KEY"] = os.getenv(
    "FLASK_SECRET_KEY",
    "development-secret-key-change-later",
)

app.config["MAX_CONTENT_LENGTH"] = (
    10 * 1024 * 1024
)


PRODUCT_OPTIONS = [
    "Account",
    "Billing",
    "Mobile App",
    "Web Platform",
    "Subscription",
    "Other",
]

CONTACT_METHODS = [
    "Email",
    "Phone",
    "Live Chat",
]

TICKET_STATUSES = [
    "Open",
    "In Progress",
    "Pending Customer",
    "Escalated",
    "Resolved",
    "Closed",
]

PRIORITY_OPTIONS = [
    "Unassigned",
    "Low",
    "Medium",
    "High",
    "Critical",
]

CATEGORY_OPTIONS = [
    "Account",
    "Billing",
    "Technical",
    "Subscription",
    "Product",
    "Feature Request",
    "Cancellation",
    "Other",
]

RESPONSE_STATUSES = [
    "Draft",
    "Approved",
]

AGENT_OPTIONS = [
    "Ava Patel",
    "Daniel Smith",
    "Emma Wilson",
    "James Brown",
    "Priya Kumar",
]

SORT_OPTIONS = [
    {
        "value": "newest",
        "label": "Newest first",
    },
    {
        "value": "oldest",
        "label": "Oldest first",
    },
    {
        "value": "priority_high",
        "label": "Highest priority",
    },
    {
        "value": "priority_low",
        "label": "Lowest priority",
    },
    {
        "value": "customer",
        "label": "Customer name",
    },
    {
        "value": "status",
        "label": "Ticket status",
    },
]


initialise_database()


def empty_form_data() -> dict[str, str]:
    """
    Return default ticket-form values.
    """
    return {
        "customer_name": "",
        "customer_email": "",
        "subject": "",
        "description": "",
        "product": "",
        "contact_method": "Email",
    }


def validate_ticket_form(
    form_data: dict[str, str],
) -> dict[str, str]:
    """
    Validate submitted customer ticket information.
    """
    errors: dict[str, str] = {}

    customer_name = form_data.get(
        "customer_name",
        "",
    ).strip()

    customer_email = form_data.get(
        "customer_email",
        "",
    ).strip()

    subject = form_data.get(
        "subject",
        "",
    ).strip()

    description = form_data.get(
        "description",
        "",
    ).strip()

    product = form_data.get(
        "product",
        "",
    ).strip()

    contact_method = form_data.get(
        "contact_method",
        "",
    ).strip()

    if not customer_name:
        errors["customer_name"] = (
            "Customer name is required."
        )

    elif len(customer_name) > 100:
        errors["customer_name"] = (
            "Customer name must be "
            "100 characters or fewer."
        )

    if not customer_email:
        errors["customer_email"] = (
            "Customer email is required."
        )

    elif (
        "@" not in customer_email
        or "." not in customer_email.rsplit(
            "@",
            1,
        )[-1]
    ):
        errors["customer_email"] = (
            "Enter a valid email address."
        )

    elif len(customer_email) > 254:
        errors["customer_email"] = (
            "Customer email is too long."
        )

    if not subject:
        errors["subject"] = (
            "Ticket subject is required."
        )

    elif len(subject) > 150:
        errors["subject"] = (
            "Ticket subject must be "
            "150 characters or fewer."
        )

    if not description:
        errors["description"] = (
            "Issue description is required."
        )

    elif len(description) < 20:
        errors["description"] = (
            "Please provide at least "
            "20 characters of detail."
        )

    elif len(description) > 5000:
        errors["description"] = (
            "Issue description must be "
            "5,000 characters or fewer."
        )

    if product not in PRODUCT_OPTIONS:
        errors["product"] = (
            "Select a valid product or service."
        )

    if contact_method not in CONTACT_METHODS:
        errors["contact_method"] = (
            "Select a valid contact method."
        )

    return errors


def calculate_ticket_statistics(
    tickets: list[dict],
) -> dict[str, int]:
    """
    Calculate statistics for the current filtered result set.
    """
    return {
        "total": len(tickets),

        "open": sum(
            1
            for ticket in tickets
            if ticket["status"] == "Open"
        ),

        "active": sum(
            1
            for ticket in tickets
            if ticket["status"] not in {
                "Resolved",
                "Closed",
            }
        ),

        "high_priority": sum(
            1
            for ticket in tickets
            if ticket["priority"] in {
                "High",
                "Critical",
            }
        ),

        "resolved": sum(
            1
            for ticket in tickets
            if ticket["status"] == "Resolved"
        ),
    }


def get_ticket_filters() -> dict[str, str]:
    """
    Read ticket search and filter values from the URL.
    """
    return {
        "query": request.args.get(
            "query",
            "",
        ).strip(),

        "status": request.args.get(
            "status",
            "",
        ).strip(),

        "priority": request.args.get(
            "priority",
            "",
        ).strip(),

        "category": request.args.get(
            "category",
            "",
        ).strip(),

        "assigned_agent": request.args.get(
            "assigned_agent",
            "",
        ).strip(),

        "sort_by": request.args.get(
            "sort_by",
            "newest",
        ).strip(),
    }


def ticket_template_context(
    *,
    ticket: dict,
    retrieved_chunks=None,
    retrieval_query=None,
) -> dict:
    """
    Return shared ticket-detail template values.
    """
    return {
        "ticket": ticket,
        "retrieved_chunks": (
            retrieved_chunks or []
        ),
        "retrieval_query": retrieval_query,
        "ticket_events": get_ticket_events(
            ticket["id"]
        ),
        "ticket_statuses": TICKET_STATUSES,
        "response_statuses": RESPONSE_STATUSES,
        "agent_options": AGENT_OPTIONS,
    }


def api_error(
    message: str,
    status_code: int,
):
    """
    Return a consistent JSON error response.
    """
    return jsonify(
        {
            "success": False,
            "error": message,
        }
    ), status_code


@app.route(
    "/",
    methods=["GET", "POST"],
)
def home():
    """
    Display and process the ticket form.
    """
    form_data = empty_form_data()

    errors: dict[str, str] = {}
    success_message = None
    database_error = None
    submitted_ticket = None

    if request.method == "POST":
        form_data = {
            "customer_name": request.form.get(
                "customer_name",
                "",
            ),
            "customer_email": request.form.get(
                "customer_email",
                "",
            ),
            "subject": request.form.get(
                "subject",
                "",
            ),
            "description": request.form.get(
                "description",
                "",
            ),
            "product": request.form.get(
                "product",
                "",
            ),
            "contact_method": request.form.get(
                "contact_method",
                "",
            ),
        }

        errors = validate_ticket_form(
            form_data
        )

        if not errors:
            cleaned_ticket = {
                key: value.strip()
                for key, value in form_data.items()
            }

            try:
                ticket_id = create_ticket(
                    customer_name=cleaned_ticket[
                        "customer_name"
                    ],
                    customer_email=cleaned_ticket[
                        "customer_email"
                    ],
                    subject=cleaned_ticket[
                        "subject"
                    ],
                    description=cleaned_ticket[
                        "description"
                    ],
                    product=cleaned_ticket[
                        "product"
                    ],
                    contact_method=cleaned_ticket[
                        "contact_method"
                    ],
                )

                submitted_ticket = {
                    **cleaned_ticket,
                    "id": ticket_id,
                    "status": "Open",
                    "priority": "Unassigned",
                }

                success_message = (
                    f"Ticket #{ticket_id} "
                    "was saved successfully."
                )

                form_data = empty_form_data()

            except Exception:
                app.logger.exception(
                    "Ticket creation failed."
                )

                database_error = (
                    "The ticket could not be saved. "
                    "Please try again."
                )

    return render_template(
        "index.html",
        form_data=form_data,
        errors=errors,
        success_message=success_message,
        database_error=database_error,
        submitted_ticket=submitted_ticket,
        product_options=PRODUCT_OPTIONS,
        contact_methods=CONTACT_METHODS,
    )


@app.get("/tickets")
def ticket_dashboard():
    """
    Display searched and filtered tickets.
    """
    filters = get_ticket_filters()

    tickets = search_tickets(
        query=filters["query"],
        status=filters["status"],
        priority=filters["priority"],
        category=filters["category"],
        assigned_agent=filters[
            "assigned_agent"
        ],
        sort_by=filters["sort_by"],
        limit=500,
    )

    statistics = calculate_ticket_statistics(
        tickets
    )

    return render_template(
        "tickets.html",
        tickets=tickets,
        statistics=statistics,
        filters=filters,
        ticket_statuses=TICKET_STATUSES,
        priority_options=PRIORITY_OPTIONS,
        category_options=CATEGORY_OPTIONS,
        agent_options=AGENT_OPTIONS,
        sort_options=SORT_OPTIONS,
    )


@app.get("/tickets/export.csv")
def export_tickets_csv():
    """
    Export the current filtered ticket list as CSV.
    """
    filters = get_ticket_filters()

    tickets = search_tickets(
        query=filters["query"],
        status=filters["status"],
        priority=filters["priority"],
        category=filters["category"],
        assigned_agent=filters[
            "assigned_agent"
        ],
        sort_by=filters["sort_by"],
        limit=1000,
    )

    output = io.StringIO(
        newline=""
    )

    writer = csv.writer(
        output
    )

    writer.writerow(
        [
            "Ticket ID",
            "Customer Name",
            "Customer Email",
            "Subject",
            "Description",
            "Product",
            "Contact Method",
            "Status",
            "Assigned Agent",
            "Priority",
            "Priority Score",
            "Category",
            "Sentiment",
            "Urgency",
            "Response Status",
            "Created At",
            "Updated At",
        ]
    )

    for ticket in tickets:
        writer.writerow(
            [
                ticket["id"],
                ticket["customer_name"],
                ticket["customer_email"],
                ticket["subject"],
                ticket["description"],
                ticket["product"],
                ticket["contact_method"],
                ticket["status"],
                ticket["assigned_agent"] or "",
                ticket["priority"],
                (
                    ticket["priority_score"]
                    if ticket["priority_score"]
                    is not None
                    else ""
                ),
                ticket["category"] or "",
                ticket["sentiment"] or "",
                ticket["urgency"] or "",
                ticket["response_status"],
                ticket["created_at"],
                ticket["updated_at"],
            ]
        )

    response = make_response(
        output.getvalue()
    )

    response.headers["Content-Type"] = (
        "text/csv; charset=utf-8"
    )

    response.headers[
        "Content-Disposition"
    ] = (
        "attachment; "
        "filename=support-tickets.csv"
    )

    return response


@app.get(
    "/tickets/<int:ticket_id>"
)
def ticket_detail(
    ticket_id: int,
):
    """
    Display one ticket.
    """
    ticket = get_ticket(
        ticket_id
    )

    if ticket is None:
        abort(
            404,
            description=(
                "The requested support ticket "
                "could not be found."
            ),
        )

    return render_template(
        "ticket_detail.html",
        **ticket_template_context(
            ticket=ticket
        ),
    )


@app.post(
    "/tickets/<int:ticket_id>/classify"
)
def classify_support_ticket(
    ticket_id: int,
):
    """
    Classify a support ticket.
    """
    ticket = get_ticket(
        ticket_id
    )

    if ticket is None:
        abort(404)

    try:
        classification = classify_ticket(
            subject=ticket["subject"],
            description=ticket["description"],
            product=ticket["product"],
        )

        updated = update_ticket_category(
            ticket_id=ticket_id,
            category=(
                classification.category.value
            ),
            confidence=(
                classification.confidence
            ),
            reason=classification.reason,
        )

        if not updated:
            raise RuntimeError(
                "The classification "
                "could not be saved."
            )

        flash(
            (
                f"Ticket classified as "
                f"{classification.category.value}."
            ),
            "success",
        )

    except ClassificationServiceError as exc:
        flash(
            str(exc),
            "error",
        )

    except Exception:
        app.logger.exception(
            "Classification failed."
        )

        flash(
            "The ticket could not be classified.",
            "error",
        )

    return redirect(
        url_for(
            "ticket_detail",
            ticket_id=ticket_id,
        )
    )


@app.post(
    "/tickets/<int:ticket_id>/analyse-sentiment"
)
def analyse_support_ticket_sentiment(
    ticket_id: int,
):
    """
    Analyse customer sentiment and urgency.
    """
    ticket = get_ticket(
        ticket_id
    )

    if ticket is None:
        abort(404)

    try:
        analysis = analyse_ticket_sentiment(
            subject=ticket["subject"],
            description=ticket["description"],
            product=ticket["product"],
        )

        updated = update_ticket_sentiment(
            ticket_id=ticket_id,
            sentiment=analysis.sentiment.value,
            sentiment_confidence=(
                analysis.sentiment_confidence
            ),
            urgency=analysis.urgency.value,
            urgency_confidence=(
                analysis.urgency_confidence
            ),
            reason=analysis.reason,
        )

        if not updated:
            raise RuntimeError(
                "The sentiment result "
                "could not be saved."
            )

        flash(
            (
                f"Sentiment detected as "
                f"{analysis.sentiment.value}; "
                f"urgency is "
                f"{analysis.urgency.value}."
            ),
            "success",
        )

    except SentimentServiceError as exc:
        flash(
            str(exc),
            "error",
        )

    except Exception:
        app.logger.exception(
            "Sentiment analysis failed."
        )

        flash(
            (
                "Sentiment and urgency "
                "could not be analysed."
            ),
            "error",
        )

    return redirect(
        url_for(
            "ticket_detail",
            ticket_id=ticket_id,
        )
    )


@app.post(
    "/tickets/<int:ticket_id>/calculate-priority"
)
def calculate_support_ticket_priority(
    ticket_id: int,
):
    """
    Calculate ticket priority.
    """
    ticket = get_ticket(
        ticket_id
    )

    if ticket is None:
        abort(404)

    try:
        result = calculate_ticket_priority(
            urgency=ticket["urgency"],
            urgency_confidence=(
                ticket["urgency_confidence"]
            ),
            sentiment=ticket["sentiment"],
            sentiment_confidence=(
                ticket["sentiment_confidence"]
            ),
            category=ticket["category"],
        )

        updated = update_ticket_priority(
            ticket_id=ticket_id,
            priority=result.priority,
            score=result.score,
            reason=result.reason,
        )

        if not updated:
            raise RuntimeError(
                "The priority result "
                "could not be saved."
            )

        flash(
            (
                f"Priority set to "
                f"{result.priority} with a "
                f"score of {result.score}/100."
            ),
            "success",
        )

    except PriorityServiceError as exc:
        flash(
            str(exc),
            "error",
        )

    except Exception:
        app.logger.exception(
            "Priority calculation failed."
        )

        flash(
            "Priority could not be calculated.",
            "error",
        )

    return redirect(
        url_for(
            "ticket_detail",
            ticket_id=ticket_id,
        )
    )


@app.post(
    "/tickets/<int:ticket_id>/retrieve-knowledge"
)
def retrieve_ticket_knowledge(
    ticket_id: int,
):
    """
    Retrieve relevant knowledge chunks.
    """
    ticket = get_ticket(
        ticket_id
    )

    if ticket is None:
        abort(404)

    try:
        result_limit = int(
            request.form.get(
                "result_limit",
                "4",
            )
        )

    except ValueError:
        result_limit = 4

    try:
        (
            retrieval_query,
            retrieved_chunks,
        ) = retrieve_for_ticket(
            subject=ticket["subject"],
            description=ticket["description"],
            product=ticket["product"],
            category=ticket["category"],
            result_limit=result_limit,
        )

        if retrieved_chunks:
            flash(
                (
                    f"Retrieved "
                    f"{len(retrieved_chunks)} "
                    f"knowledge chunk(s)."
                ),
                "success",
            )

        else:
            flash(
                (
                    "No indexed knowledge chunks "
                    "are currently available."
                ),
                "error",
            )

        return render_template(
            "ticket_detail.html",
            **ticket_template_context(
                ticket=ticket,
                retrieved_chunks=(
                    retrieved_chunks
                ),
                retrieval_query=(
                    retrieval_query
                ),
            ),
        )

    except KnowledgeRetrievalError as exc:
        flash(
            str(exc),
            "error",
        )

        return redirect(
            url_for(
                "ticket_detail",
                ticket_id=ticket_id,
            )
        )


@app.post(
    "/tickets/<int:ticket_id>/generate-response"
)
def generate_ticket_response(
    ticket_id: int,
):
    """
    Generate a grounded customer response.
    """
    ticket = get_ticket(
        ticket_id
    )

    if ticket is None:
        abort(404)

    try:
        (
            _retrieval_query,
            retrieved_chunks,
        ) = retrieve_for_ticket(
            subject=ticket["subject"],
            description=ticket["description"],
            product=ticket["product"],
            category=ticket["category"],
            result_limit=4,
        )

        generated = (
            generate_grounded_support_response(
                ticket=ticket,
                retrieved_chunks=(
                    retrieved_chunks
                ),
            )
        )

        sources = [
            {
                "article_id": article_id,
                "title": title,
            }
            for article_id, title in zip(
                generated.source_article_ids,
                generated.source_titles,
            )
        ]

        updated = save_generated_response(
            ticket_id=ticket_id,
            response_text=(
                generated.response_text
            ),
            internal_note=(
                generated.internal_note
            ),
            sources=sources,
        )

        if not updated:
            raise RuntimeError(
                "The generated response "
                "could not be saved."
            )

        flash(
            "A grounded response was generated.",
            "success",
        )

    except (
        KnowledgeRetrievalError,
        ResponseGenerationError,
    ) as exc:
        flash(
            str(exc),
            "error",
        )

    except Exception:
        app.logger.exception(
            "Response generation failed."
        )

        flash(
            (
                "The customer response "
                "could not be generated."
            ),
            "error",
        )

    return redirect(
        url_for(
            "ticket_detail",
            ticket_id=ticket_id,
        )
    )


@app.post(
    "/tickets/<int:ticket_id>/save-response"
)
def save_ticket_response_route(
    ticket_id: int,
):
    """
    Save an edited or approved response.
    """
    ticket = get_ticket(
        ticket_id
    )

    if ticket is None:
        abort(404)

    response_text = request.form.get(
        "generated_response",
        "",
    ).strip()

    internal_note = request.form.get(
        "response_internal_note",
        "",
    ).strip()

    response_status = request.form.get(
        "response_status",
        "Draft",
    ).strip()

    if not response_text:
        flash(
            "The response cannot be empty.",
            "error",
        )

        return redirect(
            url_for(
                "ticket_detail",
                ticket_id=ticket_id,
            )
        )

    if response_status not in RESPONSE_STATUSES:
        response_status = "Draft"

    updated = update_ticket_response(
        ticket_id=ticket_id,
        response_text=response_text,
        internal_note=internal_note,
        response_status=response_status,
    )

    if updated:
        flash(
            (
                f"Response saved as "
                f"{response_status}."
            ),
            "success",
        )

    else:
        flash(
            "The response could not be saved.",
            "error",
        )

    return redirect(
        url_for(
            "ticket_detail",
            ticket_id=ticket_id,
        )
    )


@app.post(
    "/tickets/<int:ticket_id>/workflow"
)
def update_ticket_workflow_route(
    ticket_id: int,
):
    """
    Update ticket assignment and status.
    """
    ticket = get_ticket(
        ticket_id
    )

    if ticket is None:
        abort(404)

    status = request.form.get(
        "status",
        "Open",
    ).strip()

    assigned_agent = request.form.get(
        "assigned_agent",
        "",
    ).strip()

    if status not in TICKET_STATUSES:
        flash(
            "Select a valid status.",
            "error",
        )

        return redirect(
            url_for(
                "ticket_detail",
                ticket_id=ticket_id,
            )
        )

    if (
        assigned_agent
        and assigned_agent not in AGENT_OPTIONS
    ):
        flash(
            "Select a valid support agent.",
            "error",
        )

        return redirect(
            url_for(
                "ticket_detail",
                ticket_id=ticket_id,
            )
        )

    updated = update_ticket_workflow(
        ticket_id=ticket_id,
        status=status,
        assigned_agent=assigned_agent,
    )

    if updated:
        flash(
            "Ticket workflow updated.",
            "success",
        )

    else:
        flash(
            "The workflow could not be updated.",
            "error",
        )

    return redirect(
        url_for(
            "ticket_detail",
            ticket_id=ticket_id,
        )
    )


@app.post(
    "/tickets/<int:ticket_id>/notes"
)
def add_ticket_note_route(
    ticket_id: int,
):
    """
    Add an internal note to the ticket timeline.
    """
    ticket = get_ticket(
        ticket_id
    )

    if ticket is None:
        abort(404)

    note = request.form.get(
        "note",
        "",
    ).strip()

    created_by = request.form.get(
        "created_by",
        "",
    ).strip()

    if not created_by:
        created_by = (
            ticket.get("assigned_agent")
            or "Support agent"
        )

    if not note:
        flash(
            "The internal note cannot be empty.",
            "error",
        )

        return redirect(
            url_for(
                "ticket_detail",
                ticket_id=ticket_id,
            )
        )

    if len(note) > 2000:
        flash(
            (
                "The internal note must be "
                "2,000 characters or fewer."
            ),
            "error",
        )

        return redirect(
            url_for(
                "ticket_detail",
                ticket_id=ticket_id,
            )
        )

    add_ticket_note(
        ticket_id=ticket_id,
        note=note,
        created_by=created_by,
    )

    flash(
        "Internal note added.",
        "success",
    )

    return redirect(
        url_for(
            "ticket_detail",
            ticket_id=ticket_id,
        )
    )


@app.get("/analytics")
def analytics_dashboard():
    """
    Display ticket analytics.
    """
    summary = get_analytics_summary()

    status_counts = get_ticket_counts_by_field(
        "status"
    )

    priority_counts = get_ticket_counts_by_field(
        "priority"
    )

    category_counts = get_ticket_counts_by_field(
        "category"
    )

    product_counts = get_ticket_counts_by_field(
        "product"
    )

    daily_counts = get_daily_ticket_counts(
        days=14
    )

    agent_performance = get_agent_performance()

    maximum_status_count = max(
        (
            item["count"]
            for item in status_counts
        ),
        default=1,
    )

    maximum_priority_count = max(
        (
            item["count"]
            for item in priority_counts
        ),
        default=1,
    )

    maximum_category_count = max(
        (
            item["count"]
            for item in category_counts
        ),
        default=1,
    )

    maximum_product_count = max(
        (
            item["count"]
            for item in product_counts
        ),
        default=1,
    )

    maximum_daily_count = max(
        (
            item["count"]
            for item in daily_counts
        ),
        default=1,
    )

    return render_template(
        "analytics.html",
        summary=summary,
        status_counts=status_counts,
        priority_counts=priority_counts,
        category_counts=category_counts,
        product_counts=product_counts,
        daily_counts=daily_counts,
        agent_performance=agent_performance,
        maximum_status_count=(
            maximum_status_count
        ),
        maximum_priority_count=(
            maximum_priority_count
        ),
        maximum_category_count=(
            maximum_category_count
        ),
        maximum_product_count=(
            maximum_product_count
        ),
        maximum_daily_count=(
            maximum_daily_count
        ),
    )


@app.route(
    "/knowledge-base",
    methods=["GET", "POST"],
)
def knowledge_base():
    """
    Display and process knowledge documents.
    """
    if request.method == "POST":
        uploaded_file = request.files.get(
            "knowledge_file"
        )

        try:
            document = process_knowledge_file(
                uploaded_file
            )

            article_id = create_knowledge_article(
                title=document["title"],
                original_filename=document[
                    "original_filename"
                ],
                stored_filename=document[
                    "stored_filename"
                ],
                file_type=document["file_type"],
                content=document["content"],
                word_count=document["word_count"],
            )

            article = get_knowledge_article(
                article_id
            )

            if article is None:
                raise RuntimeError(
                    "The saved article "
                    "could not be retrieved."
                )

            try:
                chunk_count = (
                    index_knowledge_article(
                        article
                    )
                )

                update_knowledge_index_status(
                    article_id=article_id,
                    chunk_count=chunk_count,
                )

                flash(
                    (
                        f"Article #{article_id} "
                        f"was indexed into "
                        f"{chunk_count} chunk(s)."
                    ),
                    "success",
                )

            except KnowledgeIndexError as exc:
                flash(
                    (
                        "The article was uploaded, "
                        f"but indexing failed: {exc}"
                    ),
                    "error",
                )

            return redirect(
                url_for(
                    "knowledge_base"
                )
            )

        except KnowledgeBaseError as exc:
            flash(
                str(exc),
                "error",
            )

        except Exception:
            app.logger.exception(
                "Knowledge upload failed."
            )

            flash(
                "The document could not be saved.",
                "error",
            )

    articles = get_all_knowledge_articles()

    total_words = sum(
        article["word_count"]
        for article in articles
    )

    total_chunks = sum(
        article["chunk_count"]
        for article in articles
    )

    try:
        vector_count = get_vector_count()

    except KnowledgeIndexError:
        vector_count = total_chunks

    return render_template(
        "knowledge_base.html",
        articles=articles,
        total_words=total_words,
        total_chunks=total_chunks,
        vector_count=vector_count,
    )


@app.get(
    "/knowledge-base/<int:article_id>"
)
def knowledge_article_detail(
    article_id: int,
):
    """
    Display one knowledge article.
    """
    article = get_knowledge_article(
        article_id
    )

    if article is None:
        abort(
            404,
            description=(
                "The requested knowledge article "
                "could not be found."
            ),
        )

    return render_template(
        "knowledge_article.html",
        article=article,
    )


@app.post(
    "/knowledge-base/<int:article_id>/index"
)
def index_knowledge_article_route(
    article_id: int,
):
    """
    Index or reindex one article.
    """
    article = get_knowledge_article(
        article_id
    )

    if article is None:
        abort(404)

    try:
        chunk_count = index_knowledge_article(
            article
        )

        updated = update_knowledge_index_status(
            article_id=article_id,
            chunk_count=chunk_count,
        )

        if not updated:
            raise RuntimeError(
                "The indexing status "
                "could not be saved."
            )

        flash(
            (
                f"Article indexed into "
                f"{chunk_count} chunk(s)."
            ),
            "success",
        )

    except KnowledgeIndexError as exc:
        flash(
            str(exc),
            "error",
        )

    except Exception:
        app.logger.exception(
            "Knowledge indexing failed."
        )

        flash(
            "The article could not be indexed.",
            "error",
        )

    return redirect(
        url_for(
            "knowledge_base"
        )
    )


@app.post(
    "/knowledge-base/<int:article_id>/delete"
)
def remove_knowledge_article(
    article_id: int,
):
    """
    Delete a knowledge article and its vectors.
    """
    article = get_knowledge_article(
        article_id
    )

    if article is None:
        abort(404)

    try:
        delete_article_vectors(
            article_id
        )

        deleted = delete_knowledge_article(
            article_id
        )

        if not deleted:
            raise RuntimeError(
                "The article record "
                "could not be deleted."
            )

        delete_stored_file(
            article["stored_filename"]
        )

        flash(
            "Knowledge article deleted.",
            "success",
        )

    except Exception:
        app.logger.exception(
            "Knowledge deletion failed."
        )

        flash(
            "The article could not be deleted.",
            "error",
        )

    return redirect(
        url_for(
            "knowledge_base"
        )
    )


@app.get("/api/health")
def api_health():
    """
    Return API health data.
    """
    try:
        vector_count = get_vector_count()
        vector_status = "available"

    except KnowledgeIndexError:
        vector_count = 0
        vector_status = "unavailable"

    return jsonify(
        {
            "success": True,
            "data": {
                "application": (
                    "AI Customer Support "
                    "Ticket Copilot"
                ),
                "database": "available",
                "vector_store": vector_status,
                "stored_vectors": vector_count,
            },
        }
    )


@app.get("/api/tickets")
def api_get_tickets():
    """
    Return ticket search results as JSON.
    """
    query = request.args.get(
        "query",
        "",
    ).strip()

    status = request.args.get(
        "status",
        "",
    ).strip()

    priority = request.args.get(
        "priority",
        "",
    ).strip()

    category = request.args.get(
        "category",
        "",
    ).strip()

    assigned_agent = request.args.get(
        "assigned_agent",
        "",
    ).strip()

    sort_by = request.args.get(
        "sort_by",
        "newest",
    ).strip()

    try:
        limit = int(
            request.args.get(
                "limit",
                "100",
            )
        )

    except ValueError:
        return api_error(
            "The limit must be a number.",
            400,
        )

    tickets = search_tickets(
        query=query,
        status=status,
        priority=priority,
        category=category,
        assigned_agent=assigned_agent,
        sort_by=sort_by,
        limit=limit,
    )

    return jsonify(
        {
            "success": True,
            "count": len(tickets),
            "data": tickets,
        }
    )


@app.get(
    "/api/tickets/<int:ticket_id>"
)
def api_get_ticket(
    ticket_id: int,
):
    """
    Return one ticket and its timeline.
    """
    ticket = get_ticket(
        ticket_id
    )

    if ticket is None:
        return api_error(
            "The requested ticket was not found.",
            404,
        )

    return jsonify(
        {
            "success": True,
            "data": {
                "ticket": ticket,
                "events": get_ticket_events(
                    ticket_id
                ),
            },
        }
    )


@app.post("/api/tickets")
def api_create_ticket():
    """
    Create a ticket from a JSON request.
    """
    payload = request.get_json(
        silent=True
    )

    if not isinstance(
        payload,
        dict,
    ):
        return api_error(
            "A JSON request body is required.",
            400,
        )

    form_data = {
        "customer_name": str(
            payload.get(
                "customer_name",
                "",
            )
        ),
        "customer_email": str(
            payload.get(
                "customer_email",
                "",
            )
        ),
        "subject": str(
            payload.get(
                "subject",
                "",
            )
        ),
        "description": str(
            payload.get(
                "description",
                "",
            )
        ),
        "product": str(
            payload.get(
                "product",
                "",
            )
        ),
        "contact_method": str(
            payload.get(
                "contact_method",
                "",
            )
        ),
    }

    errors = validate_ticket_form(
        form_data
    )

    if errors:
        return jsonify(
            {
                "success": False,
                "error": (
                    "The submitted ticket "
                    "contains validation errors."
                ),
                "fields": errors,
            }
        ), 400

    ticket_id = create_ticket(
        customer_name=form_data[
            "customer_name"
        ].strip(),
        customer_email=form_data[
            "customer_email"
        ].strip(),
        subject=form_data[
            "subject"
        ].strip(),
        description=form_data[
            "description"
        ].strip(),
        product=form_data[
            "product"
        ].strip(),
        contact_method=form_data[
            "contact_method"
        ].strip(),
    )

    return jsonify(
        {
            "success": True,
            "message": (
                "Support ticket created."
            ),
            "data": get_ticket(
                ticket_id
            ),
        }
    ), 201


@app.patch(
    "/api/tickets/<int:ticket_id>/workflow"
)
def api_update_ticket_workflow(
    ticket_id: int,
):
    """
    Update ticket workflow from JSON.
    """
    ticket = get_ticket(
        ticket_id
    )

    if ticket is None:
        return api_error(
            "The requested ticket was not found.",
            404,
        )

    payload = request.get_json(
        silent=True
    )

    if not isinstance(
        payload,
        dict,
    ):
        return api_error(
            "A JSON request body is required.",
            400,
        )

    status = str(
        payload.get(
            "status",
            ticket["status"],
        )
    ).strip()

    assigned_agent = str(
        payload.get(
            "assigned_agent",
            ticket["assigned_agent"] or "",
        )
    ).strip()

    if status not in TICKET_STATUSES:
        return api_error(
            "Invalid ticket status.",
            400,
        )

    if (
        assigned_agent
        and assigned_agent not in AGENT_OPTIONS
    ):
        return api_error(
            "Invalid assigned agent.",
            400,
        )

    updated = update_ticket_workflow(
        ticket_id=ticket_id,
        status=status,
        assigned_agent=assigned_agent,
    )

    if not updated:
        return api_error(
            "The workflow could not be updated.",
            500,
        )

    return jsonify(
        {
            "success": True,
            "message": (
                "Ticket workflow updated."
            ),
            "data": get_ticket(
                ticket_id
            ),
        }
    )


@app.get("/api/analytics")
def api_analytics():
    """
    Return support analytics as JSON.
    """
    return jsonify(
        {
            "success": True,
            "data": {
                "summary": (
                    get_analytics_summary()
                ),
                "by_status": (
                    get_ticket_counts_by_field(
                        "status"
                    )
                ),
                "by_priority": (
                    get_ticket_counts_by_field(
                        "priority"
                    )
                ),
                "by_category": (
                    get_ticket_counts_by_field(
                        "category"
                    )
                ),
                "by_product": (
                    get_ticket_counts_by_field(
                        "product"
                    )
                ),
                "daily_ticket_counts": (
                    get_daily_ticket_counts(
                        days=14
                    )
                ),
                "agent_performance": (
                    get_agent_performance()
                ),
            },
        }
    )


@app.errorhandler(404)
def handle_not_found(error):
    """
    Display a controlled not-found page.
    """
    return render_template(
        "ticket_detail.html",
        ticket=None,
        retrieved_chunks=[],
        retrieval_query=None,
        ticket_events=[],
        ticket_statuses=TICKET_STATUSES,
        response_statuses=RESPONSE_STATUSES,
        agent_options=AGENT_OPTIONS,
        error_message=getattr(
            error,
            "description",
            (
                "The requested page "
                "could not be found."
            ),
        ),
    ), 404


@app.errorhandler(413)
def handle_file_too_large(error):
    """
    Handle uploads over 10 MB.
    """
    flash(
        (
            "The uploaded file is too large. "
            "The maximum size is 10 MB."
        ),
        "error",
    )

    return redirect(
        url_for(
            "knowledge_base"
        )
    )


@app.get("/health")
def health_check():
    """
    Return browser-accessible health data.
    """
    try:
        vector_count = get_vector_count()
        vector_status = "available"

    except KnowledgeIndexError:
        vector_count = 0
        vector_status = "unavailable"

    return {
        "status": "healthy",
        "application": (
            "AI Customer Support Ticket Copilot"
        ),
        "database": "available",
        "vector_store": vector_status,
        "stored_vectors": vector_count,
    }


if __name__ == "__main__":
    debug_mode = (
        os.getenv(
            "FLASK_DEBUG",
            "false",
        ).strip().lower()
        == "true"
    )

    app.run(
        debug=debug_mode,
        threaded=True,
    )