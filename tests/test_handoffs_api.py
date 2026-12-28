from datetime import datetime, timezone
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


REPOSITORY_PATH = "app.api.endpoints.handoffs.LogRepository"


def create_handoff(
    handoff_id="mock-001", priority="normal", category="ambiguous_response"
):

    return {
        "_id": handoff_id,
        "run_id": "SIM-TEST",
        "visit_id": 4,
        "customer_id": 4,
        "category": category,
        "priority": priority,
        "reason": "Customer requires assistance",
        "status": "pending",
        "created_at": datetime(2026, 12, 28, 10, 0, tzinfo=timezone.utc),
    }


def test_get_pending_handoffs():

    with patch(REPOSITORY_PATH) as repository:

        repository.return_value.get_pending_handoffs.return_value = [create_handoff()]

        response = client.get("/api/handoffs")

        assert response.status_code == 200

        assert response.json()["total_handoffs"] == 1


def test_handoff_details():

    with patch(REPOSITORY_PATH) as repository:

        repository.return_value.get_pending_handoffs.return_value = [create_handoff()]

        response = client.get("/api/handoffs")

        handoff = response.json()["handoffs"][0]

        assert handoff["handoff_id"] == "mock-001"

        assert handoff["category"] == "ambiguous_response"

        assert handoff["status"] == "pending"


def test_urgent_handoff_priority():

    normal = create_handoff()

    urgent = create_handoff(
        handoff_id="mock-002", priority="high", category="urgent_safety"
    )

    with patch(REPOSITORY_PATH) as repository:

        repository.return_value.get_pending_handoffs.return_value = [normal, urgent]

        response = client.get("/api/handoffs")

        handoffs = response.json()["handoffs"]

        assert handoffs[0]["priority"] == "high"

        assert handoffs[1]["priority"] == "normal"


def test_empty_handoffs():

    with patch(REPOSITORY_PATH) as repository:

        repository.return_value.get_pending_handoffs.return_value = []

        response = client.get("/api/handoffs")

        assert response.status_code == 200

        assert response.json()["total_handoffs"] == 0

        assert response.json()["handoffs"] == []


def test_handoff_database_failure():

    with patch(REPOSITORY_PATH) as repository:

        repository.return_value.get_pending_handoffs.side_effect = RuntimeError(
            "MongoDB unavailable"
        )

        response = client.get("/api/handoffs")

        assert response.status_code == 500

        assert response.json()["message"] == ("Unable to retrieve human handoffs")


def test_handoff_openapi_registration():

    response = client.get("/openapi.json")

    assert "/api/handoffs" in response.json()["paths"]
