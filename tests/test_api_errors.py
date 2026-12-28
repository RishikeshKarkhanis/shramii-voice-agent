from datetime import date
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

from app.schemas.simulation import SimulationResult

client = TestClient(app)


def test_not_found_error():

    response = client.get("/api/nonexistent-endpoint")

    assert response.status_code == 404

    data = response.json()

    assert data["success"] is False

    assert data["error_code"] == "NOT_FOUND"

    assert "message" in data


def test_method_not_allowed():

    response = client.post("/api/schedule/tomorrow")

    assert response.status_code == 405

    assert response.json()["error_code"] == ("METHOD_NOT_ALLOWED")


def test_validation_error():

    response = client.post("/api/simulation/run", json={"scenario_name": "invalid"})

    assert response.status_code == 422

    data = response.json()

    assert data["success"] is False

    assert data["error_code"] == "VALIDATION_ERROR"

    assert data["errors"]


def test_validation_error_field():

    response = client.post("/api/simulation/visit/1", json={"call_responses": []})

    assert response.status_code == 422

    errors = response.json()["errors"]

    assert any("call_responses" in error["field"] for error in errors)


def test_internal_server_error():

    with patch("app.api.endpoints.schedule.ScheduleService") as service:

        service.return_value.get_grouped_schedule.side_effect = RuntimeError(
            "Sensitive internal database error"
        )

        response = client.get("/api/schedule/tomorrow")

        assert response.status_code == 500

        data = response.json()

        assert data["success"] is False

        assert data["error_code"] == ("INTERNAL_SERVER_ERROR")

        assert "Sensitive internal" not in response.text


def test_batch_scenario_conflict():

    result = SimulationResult(
        run_id="SIM-CONFLICT-TEST",
        scenario_name="Default Simulation",
        schedule_date=date(2026, 12, 29),
        total_customers=10,
        completed_workflows=0,
        failed_workflows=0,
        customer_results=[],
        batch_result=None,
        final_schedule=[],
        errors=["Unexpected scenario visit IDs: [1, 3, 4]"],
        success=False,
    )

    with patch("app.api.endpoints.simulation.SimulationService") as service:

        service.return_value.run_batch.return_value = result

        response = client.post("/api/simulation/run", json={"scenario_name": "default"})

        assert response.status_code == 409

        assert response.json()["success"] is False

        assert response.json()["run_id"] == ("SIM-CONFLICT-TEST")


def test_openapi_title():

    response = client.get("/openapi.json")

    assert response.status_code == 200

    assert response.json()["info"]["title"] == ("Shramii Voice AI Agent")


def test_openapi_version():

    response = client.get("/openapi.json")

    assert response.json()["info"]["version"] == ("1.0.0")


def test_openapi_tags():

    response = client.get("/openapi.json")

    tags = {tag["name"] for tag in response.json()["tags"]}

    expected_tags = {
        "Health",
        "Visits",
        "Simulation",
        "Schedule",
        "Human Handoffs",
        "Audit Logs",
    }

    assert expected_tags.issubset(tags)


def test_swagger_available():

    response = client.get("/docs")

    assert response.status_code == 200


def test_redoc_available():

    response = client.get("/redoc")

    assert response.status_code == 200
