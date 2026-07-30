def test_home_page_loads(
    client,
):
    response = client.get(
        "/"
    )

    assert response.status_code == 200
    assert b"Support Copilot" in response.data


def test_ticket_dashboard_loads(
    client,
):
    response = client.get(
        "/tickets"
    )

    assert response.status_code == 200
    assert b"Ticket dashboard" in response.data


def test_knowledge_base_loads(
    client,
):
    response = client.get(
        "/knowledge-base"
    )

    assert response.status_code == 200
    assert b"Knowledge base" in response.data


def test_analytics_page_loads(
    client,
):
    response = client.get(
        "/analytics"
    )

    assert response.status_code == 200
    assert b"Support analytics" in response.data


def test_missing_ticket_returns_404(
    client,
):
    response = client.get(
        "/tickets/999999"
    )

    assert response.status_code == 404