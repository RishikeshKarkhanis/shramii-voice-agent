from datetime import date
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

from app.schemas.simulation import SimulationResult

from app.api.endpoints.simulation import simulation_lock

client = TestClient(app)


SERVICE_PATH = "app.api.endpoints.simulation.SimulationService"


def create_mock_result(success=True):

    return SimulationResult(
        run_id="SIM-TEST-001",
        scenario_name="Default Simulation",
        schedule_date=date(2026, 12, 29),
        total_customers=10,
        completed_workflows=10 if success else 0,
        failed_workflows=0 if success else 10,
        customer_results=[],
        batch_result=None,
        final_schedule=[],
        errors=[] if success else ["Simulation failed"],
        success=success,
    )


# ======================================
# TEST 1: SUCCESSFUL SIMULATION
# ======================================


def test_successful_simulation():

    with patch(SERVICE_PATH) as service:

        service.return_value.run_batch.return_value = create_mock_result()

        response = client.post("/api/simulation/run", json={"scenario_name": "default"})

        assert response.status_code == 200

        assert response.json()["success"] is True

        assert response.json()["completed_workflows"] == 10


# ======================================
# TEST 2: FAILED SIMULATION
# ======================================


def test_failed_simulation():

    with patch(SERVICE_PATH) as service:

        service.return_value.run_batch.return_value = create_mock_result(success=False)

        response = client.post("/api/simulation/run", json={"scenario_name": "default"})

        assert response.status_code == 500

        assert response.json()["success"] is False

        assert response.json()["errors"]


# ======================================
# TEST 3: SERVICE EXCEPTION
# ======================================


def test_service_exception():

    with patch(SERVICE_PATH) as service:

        service.return_value.run_batch.side_effect = RuntimeError(
            "Database unavailable"
        )

        response = client.post("/api/simulation/run", json={"scenario_name": "default"})

        assert response.status_code == 500

        assert response.json()["message"] == ("Unable to execute batch simulation")


# ======================================
# TEST 4: INVALID SCENARIO
# ======================================


def test_invalid_scenario():

    response = client.post("/api/simulation/run", json={"scenario_name": "unknown"})

    assert response.status_code == 422


# ======================================
# TEST 5: PATH TRAVERSAL
# ======================================


def test_path_traversal():

    response = client.post("/api/simulation/run", json={"scenario_name": "../../.env"})

    assert response.status_code == 422


# ======================================
# TEST 6: CONCURRENT SIMULATION
# ======================================


def test_concurrent_simulation():

    simulation_lock.acquire()

    try:

        response = client.post("/api/simulation/run", json={"scenario_name": "default"})

        assert response.status_code == 409

    finally:

        simulation_lock.release()


# ======================================
# TEST 7: LOCK RELEASE ON SUCCESS
# ======================================


def test_lock_release_on_success():

    with patch(SERVICE_PATH) as service:

        service.return_value.run_batch.return_value = create_mock_result()

        client.post("/api/simulation/run", json={"scenario_name": "default"})

    assert not simulation_lock.locked()


# ======================================
# TEST 8: LOCK RELEASE ON FAILURE
# ======================================


def test_lock_release_on_failure():

    with patch(SERVICE_PATH) as service:

        service.return_value.run_batch.side_effect = RuntimeError("Unexpected error")

        client.post("/api/simulation/run", json={"scenario_name": "default"})

    assert not simulation_lock.locked()


# ======================================
# TEST 9: OPENAPI REGISTRATION
# ======================================


def test_simulation_openapi_registration():

    response = client.get("/openapi.json")

    assert response.status_code == 200

    assert "/api/simulation/run" in response.json()["paths"]


from app.services.simulation_service import SimulationService


def test_report_generation(tmp_path):

    service = SimulationService()

    service.REPORT_DIRECTORY = tmp_path

    result = create_mock_result()

    path = service.save_report(result)

    assert path.exists()

    assert path.name == "SIM-TEST-001.json"

    saved = SimulationResult.model_validate_json(path.read_text(encoding="utf-8"))

    assert saved.run_id == result.run_id

    assert saved.success is True


def test_failed_report_generation(tmp_path):

    service = SimulationService()

    service.REPORT_DIRECTORY = tmp_path

    result = create_mock_result(success=False)

    path = service.save_report(result)

    assert path.exists()

    saved = SimulationResult.model_validate_json(path.read_text(encoding="utf-8"))

    assert saved.success is False

    assert saved.errors
