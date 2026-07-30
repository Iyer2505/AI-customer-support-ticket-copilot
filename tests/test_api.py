def test_api_health(
    client,
):
    response = client.get(
        "/api/health"
    )

    assert response.status_code == 200
    assert response.is_json

    payload = response.get_json()

    assert payload["success"] is True
    assert payload["data"][
        "database"
    ] == "available"


def test_api_ticket_list(
    client,
):
    response = client.get(
        "/api/tickets"
    )

    assert response.status_code == 200

    payload = response.get_json()

    assert payload["success"] is True
    assert isinstance(
        payload["data"],
        list,
    )


def test_api_rejects_empty_ticket(
    client,
):
    response = client.post(
        "/api/tickets",
        json={},
    )

    assert response.status_code == 400

    payload = response.get_json()

    assert payload["success"] is False
    assert "fields" in payload


def test_api_creates_ticket(
    client,
):
    response = client.post(
        "/api/tickets",
        json={
            "customer_name": (
                "API Test Customer"
            ),
            "customer_email": (
                "api-test@example.com"
            ),
            "subject": (
                "Unable to access account"
            ),
            "description": (
                "I cannot access my account "
                "after resetting my password."
            ),
            "product": "Account",
            "contact_method": "Email",
        },
    )

    assert response.status_code == 201

    payload = response.get_json()

    assert payload["success"] is True
    assert payload["data"][
        "customer_name"
    ] == "API Test Customer"


def test_api_missing_ticket(
    client,
):
    response = client.get(
        "/api/tickets/999999"
    )

    assert response.status_code == 404

    payload = response.get_json()

    assert payload["success"] is False