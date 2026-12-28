from datetime import date
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


SERVICE_PATH = "app.api.endpoints.schedule.ScheduleService"


def create_mock_schedule():

    return {
        "schedule_date": date(2026, 12, 29),
        "total_appointments": 1,
        "total_technicians": 1,
        "technicians": [
            {
                "technician_id": 1,
                "technician_name": "Rajesh Sharma",
                "specialization": "AC, Refrigerator",
                "appointments": [
                    {
                        "visit_id": 1,
                        "customer_id": 1,
                        "customer_name": "Rahul Sharma",
                        "address": "Indore",
                        "landmark": "Near C21 Mall",
                        "appliance": "AC",
                        "problem": "Not cooling",
                        "start_time": "09:00:00",
                        "end_time": "10:00:00",
                        "visit_status": "confirmed",
                        "reason": "Customer confirmed appointment",
                    }
                ],
            }
        ],
    }


# ======================================
# TEST 1: SUCCESSFUL RESPONSE
# ======================================


def test_get_tomorrow_schedule():

    with patch(SERVICE_PATH) as service:

        service.return_value.get_grouped_schedule.return_value = create_mock_schedule()

        response = client.get("/api/schedule/tomorrow")

        assert response.status_code == 200

        data = response.json()

        assert data["total_appointments"] == 1

        assert data["total_technicians"] == 1


# ======================================
# TEST 2: TECHNICIAN DETAILS
# ======================================


def test_technician_details():

    with patch(SERVICE_PATH) as service:

        service.return_value.get_grouped_schedule.return_value = create_mock_schedule()

        response = client.get("/api/schedule/tomorrow")

        technician = response.json()["technicians"][0]

        assert technician["technician_id"] == 1

        assert technician["technician_name"] == ("Rajesh Sharma")

        assert technician["specialization"] == ("AC, Refrigerator")


# ======================================
# TEST 3: APPOINTMENT DETAILS
# ======================================


def test_appointment_details():

    with patch(SERVICE_PATH) as service:

        service.return_value.get_grouped_schedule.return_value = create_mock_schedule()

        response = client.get("/api/schedule/tomorrow")

        appointment = response.json()["technicians"][0]["appointments"][0]

        assert appointment["visit_id"] == 1

        assert appointment["customer_name"] == ("Rahul Sharma")

        assert appointment["appliance"] == "AC"

        assert appointment["visit_status"] == "confirmed"


# ======================================
# TEST 4: APPOINTMENT TIMINGS
# ======================================


def test_appointment_timings():

    with patch(SERVICE_PATH) as service:

        service.return_value.get_grouped_schedule.return_value = create_mock_schedule()

        response = client.get("/api/schedule/tomorrow")

        appointment = response.json()["technicians"][0]["appointments"][0]

        assert appointment["start_time"] == "09:00:00"

        assert appointment["end_time"] == "10:00:00"


# ======================================
# TEST 5: EMPTY SCHEDULE
# ======================================


def test_empty_schedule():

    with patch(SERVICE_PATH) as service:

        service.return_value.get_grouped_schedule.return_value = {
            "schedule_date": date(2026, 12, 29),
            "total_appointments": 0,
            "total_technicians": 0,
            "technicians": [],
        }

        response = client.get("/api/schedule/tomorrow")

        assert response.status_code == 200

        assert response.json()["total_appointments"] == 0

        assert response.json()["technicians"] == []


# ======================================
# TEST 6: HUMAN HANDOFF APPOINTMENT
# ======================================


def test_handoff_appointment():

    schedule = create_mock_schedule()

    appointment = schedule["technicians"][0]["appointments"][0]

    appointment["visit_status"] = "human_handoff"

    appointment["reason"] = "Urgent safety issue"

    with patch(SERVICE_PATH) as service:

        service.return_value.get_grouped_schedule.return_value = schedule

        response = client.get("/api/schedule/tomorrow")

        appointment = response.json()["technicians"][0]["appointments"][0]

        assert appointment["visit_status"] == "human_handoff"

        assert appointment["reason"] == "Urgent safety issue"


# ======================================
# TEST 7: DATABASE FAILURE
# ======================================


def test_schedule_database_failure():

    with patch(SERVICE_PATH) as service:

        service.return_value.get_grouped_schedule.side_effect = RuntimeError(
            "Database unavailable"
        )

        response = client.get("/api/schedule/tomorrow")

        assert response.status_code == 500

        assert response.json()["message"] == ("Unable to retrieve technician schedule")


# ======================================
# TEST 8: CORRECT DATE FORWARDED
# ======================================


def test_correct_schedule_date():

    tomorrow = date(2026, 12, 29)

    with patch(SERVICE_PATH) as service:

        service.return_value.get_tomorrow_date.return_value = tomorrow

        service.return_value.get_grouped_schedule.return_value = create_mock_schedule()

        response = client.get("/api/schedule/tomorrow")

        assert response.status_code == 200

        service.return_value.get_grouped_schedule.assert_called_once_with(tomorrow)


# ======================================
# TEST 9: OPENAPI REGISTRATION
# ======================================


def test_schedule_openapi_registration():

    response = client.get("/openapi.json")

    assert response.status_code == 200

    assert "/api/schedule/tomorrow" in response.json()["paths"]
