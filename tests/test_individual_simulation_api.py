from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

from app.schemas.api import IndividualSimulationResponse

from app.services.simulation_service import VisitNotFoundError, VisitNotEligibleError

from app.api.endpoints.simulation import simulation_lock

client = TestClient(app)

SERVICE_PATH = "app.api.endpoints.simulation.SimulationService"

REQUEST_BODY = {
    "call_responses": ["2"],
    "detail_responses": [],
    "alternative_responses": [],
}


def create_mock_result(**kwargs):

    data = {
        "run_id": "SIM-TEST-INDIVIDUAL",
        "visit_id": 1,
        "customer_id": 1,
        "completed": True,
        "visited_nodes": ["calling", "decision"],
        "scheduling_applied": False,
        "success": True,
    }

    data.update(kwargs)

    return IndividualSimulationResponse(**data)


def test_individual_simulation_success():

    with patch(SERVICE_PATH) as service:

        service.return_value.run_individual.return_value = create_mock_result()

        response = client.post("/api/simulation/visit/1", json=REQUEST_BODY)

        assert response.status_code == 200

        assert response.json()["success"] is True

        assert response.json()["visit_id"] == 1


def test_scheduling_not_applied():

    with patch(SERVICE_PATH) as service:

        service.return_value.run_individual.return_value = create_mock_result()

        response = client.post("/api/simulation/visit/1", json=REQUEST_BODY)

        assert response.json()["scheduling_applied"] is False


def test_visit_not_found():

    with patch(SERVICE_PATH) as service:

        service.return_value.run_individual.side_effect = VisitNotFoundError(
            "Visit not found"
        )

        response = client.post("/api/simulation/visit/999999", json=REQUEST_BODY)

        assert response.status_code == 404


def test_visit_not_eligible():

    with patch(SERVICE_PATH) as service:

        service.return_value.run_individual.side_effect = VisitNotEligibleError(
            "Visit has already been processed"
        )

        response = client.post("/api/simulation/visit/1", json=REQUEST_BODY)

        assert response.status_code == 409


def test_invalid_visit_id():

    response = client.post("/api/simulation/visit/0", json=REQUEST_BODY)

    assert response.status_code == 422


def test_invalid_request():

    response = client.post("/api/simulation/visit/1", json={"call_responses": []})

    assert response.status_code == 422


def test_human_handoff():

    with patch(SERVICE_PATH) as service:

        service.return_value.run_individual.return_value = create_mock_result(
            visit_id=6,
            customer_id=6,
            human_handoff=True,
            handoff_category="urgent_safety",
            handoff_reason="Burning smell reported",
            visited_nodes=["calling", "detail", "handoff", "decision"],
        )

        response = client.post(
            "/api/simulation/visit/6",
            json={
                "call_responses": ["1"],
                "detail_responses": ["AC se jalne ki smell aa rahi hai"],
            },
        )

        assert response.status_code == 200

        assert response.json()["human_handoff"] is True

        assert response.json()["handoff_category"] == ("urgent_safety")


def test_failed_workflow():

    with patch(SERVICE_PATH) as service:

        service.return_value.run_individual.return_value = create_mock_result(
            completed=False, success=False, errors=["Workflow execution failed"]
        )

        response = client.post("/api/simulation/visit/1", json=REQUEST_BODY)

        assert response.status_code == 500

        assert response.json()["success"] is False


def test_unexpected_exception():

    with patch(SERVICE_PATH) as service:

        service.return_value.run_individual.side_effect = RuntimeError(
            "Unexpected error"
        )

        response = client.post("/api/simulation/visit/1", json=REQUEST_BODY)

        assert response.status_code == 500

        assert not simulation_lock.locked()


def test_concurrent_simulation():

    simulation_lock.acquire()

    try:

        response = client.post("/api/simulation/visit/1", json=REQUEST_BODY)

        assert response.status_code == 409

    finally:

        simulation_lock.release()


def test_openapi_registration():

    response = client.get("/openapi.json")

    assert "/api/simulation/visit/{visit_id}" in response.json()["paths"]
