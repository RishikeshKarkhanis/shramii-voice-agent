from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


REPOSITORY_PATH = "app.api.endpoints.logs.LogRepository"


def create_mock_logs():

    return {
        "run_id": "SIM-TEST",
        "transcripts": [{"visit_id": 1, "agent": "calling_agent", "messages": []}],
        "extracted_details": [
            {"visit_id": 1, "extracted_json": {"problem": "AC not cooling"}}
        ],
        "decisions": [
            {
                "visit_id": 1,
                "decision": "confirmed",
                "reason": "Customer confirmed appointment",
            }
        ],
        "waiting_list_logs": [{"waiting_list_id": 1, "decision": "waitlist_allocated"}],
        "human_handoffs": [
            {"visit_id": 6, "category": "urgent_safety", "priority": "high"}
        ],
    }


def test_get_run_logs():

    with patch(REPOSITORY_PATH) as repository:

        repository.return_value.get_run_logs.return_value = create_mock_logs()

        response = client.get("/api/logs/SIM-TEST")

        assert response.status_code == 200

        assert response.json()["run_id"] == "SIM-TEST"


def test_all_log_collections():

    with patch(REPOSITORY_PATH) as repository:

        repository.return_value.get_run_logs.return_value = create_mock_logs()

        response = client.get("/api/logs/SIM-TEST")

        data = response.json()

        assert len(data["transcripts"]) == 1

        assert len(data["extracted_details"]) == 1

        assert len(data["decisions"]) == 1

        assert len(data["waiting_list_logs"]) == 1

        assert len(data["human_handoffs"]) == 1


def test_extracted_json():

    with patch(REPOSITORY_PATH) as repository:

        repository.return_value.get_run_logs.return_value = create_mock_logs()

        response = client.get("/api/logs/SIM-TEST")

        extracted = response.json()["extracted_details"][0]["extracted_json"]

        assert extracted["problem"] == "AC not cooling"


def test_decision_reason():

    with patch(REPOSITORY_PATH) as repository:

        repository.return_value.get_run_logs.return_value = create_mock_logs()

        response = client.get("/api/logs/SIM-TEST")

        decision = response.json()["decisions"][0]

        assert decision["decision"] == "confirmed"

        assert decision["reason"]


def test_unknown_run():

    with patch(REPOSITORY_PATH) as repository:

        repository.return_value.get_run_logs.return_value = {
            "run_id": "UNKNOWN",
            "transcripts": [],
            "extracted_details": [],
            "decisions": [],
            "waiting_list_logs": [],
            "human_handoffs": [],
        }

        response = client.get("/api/logs/UNKNOWN")

        assert response.status_code == 404


def test_partial_run_logs():

    with patch(REPOSITORY_PATH) as repository:

        repository.return_value.get_run_logs.return_value = {
            "run_id": "SIM-PARTIAL",
            "transcripts": [{"visit_id": 1}],
        }

        response = client.get("/api/logs/SIM-PARTIAL")

        assert response.status_code == 200

        assert response.json()["decisions"] == []


def test_correct_run_id_forwarded():

    with patch(REPOSITORY_PATH) as repository:

        repository.return_value.get_run_logs.return_value = create_mock_logs()

        client.get("/api/logs/SIM-TEST")

        repository.return_value.get_run_logs.assert_called_once_with("SIM-TEST")


def test_logs_database_failure():

    with patch(REPOSITORY_PATH) as repository:

        repository.return_value.get_run_logs.side_effect = RuntimeError(
            "MongoDB unavailable"
        )

        response = client.get("/api/logs/SIM-TEST")

        assert response.status_code == 500

        assert response.json()["message"] == ("Unable to retrieve simulation audit logs")


def test_logs_openapi_registration():

    response = client.get("/openapi.json")

    assert "/api/logs/{run_id}" in response.json()["paths"]
