from datetime import date, time
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

from app.schemas.api import VisitResponse, TomorrowVisitsResponse

client = TestClient(app)


def create_mock_response():

    return TomorrowVisitsResponse(
        schedule_date=date(2026, 12, 29),
        total_visits=1,
        visits=[
            VisitResponse(
                visit_id=1,
                customer_id=1,
                customer_name="Rahul Sharma",
                appliance="AC",
                problem="Not cooling",
                address="Indore",
                landmark="Near C21 Mall",
                visit_date=date(2026, 12, 29),
                preferred_time=time(9, 0),
                status="booked",
                do_not_call=False,
                technician_name="Rajesh Sharma",
                scheduled_time=time(9, 0),
            )
        ],
    )


SERVICE_PATH = "app.api.endpoints.visits.VisitService"


# ======================================
# TEST 1: SUCCESSFUL RESPONSE
# ======================================


def test_get_tomorrow_visits():

    with patch(SERVICE_PATH) as service:

        service.return_value.get_tomorrow_visits.return_value = create_mock_response()

        response = client.get("/api/visits/tomorrow")

        assert response.status_code == 200

        data = response.json()

        assert data["total_visits"] == 1

        assert len(data["visits"]) == 1


# ======================================
# TEST 2: CUSTOMER DETAILS
# ======================================


def test_customer_details():

    with patch(SERVICE_PATH) as service:

        service.return_value.get_tomorrow_visits.return_value = create_mock_response()

        response = client.get("/api/visits/tomorrow")

        visit = response.json()["visits"][0]

        assert visit["customer_name"] == "Rahul Sharma"

        assert visit["appliance"] == "AC"

        assert visit["status"] == "booked"


# ======================================
# TEST 3: TECHNICIAN ALLOCATION
# ======================================


def test_technician_allocation():

    with patch(SERVICE_PATH) as service:

        service.return_value.get_tomorrow_visits.return_value = create_mock_response()

        response = client.get("/api/visits/tomorrow")

        visit = response.json()["visits"][0]

        assert visit["technician_name"] == "Rajesh Sharma"

        assert visit["scheduled_time"] == "09:00:00"


# ======================================
# TEST 4: NO APPOINTMENTS
# ======================================


def test_empty_visits():

    with patch(SERVICE_PATH) as service:

        service.return_value.get_tomorrow_visits.return_value = TomorrowVisitsResponse(
            schedule_date=date(2026, 12, 29), total_visits=0, visits=[]
        )

        response = client.get("/api/visits/tomorrow")

        assert response.status_code == 200

        assert response.json()["total_visits"] == 0

        assert response.json()["visits"] == []


# ======================================
# TEST 5: DATABASE FAILURE
# ======================================


def test_database_failure():

    with patch(SERVICE_PATH) as service:

        service.return_value.get_tomorrow_visits.side_effect = RuntimeError(
            "Database unavailable"
        )

        response = client.get("/api/visits/tomorrow")

        assert response.status_code == 500

        assert response.json()["message"] == (
            "Unable to retrieve tomorrow's appointments"
        )


# ======================================
# TEST 6: CANCELLED APPOINTMENT
# ======================================


def test_cancelled_appointment():

    mock_response = create_mock_response()

    visit = mock_response.visits[0]

    visit.status = "cancelled"
    visit.technician_name = None
    visit.scheduled_time = None

    with patch(SERVICE_PATH) as service:

        service.return_value.get_tomorrow_visits.return_value = mock_response

        response = client.get("/api/visits/tomorrow")

        visit = response.json()["visits"][0]

        assert visit["status"] == "cancelled"

        assert visit["technician_name"] is None

        assert visit["scheduled_time"] is None


# ======================================
# TEST 7: OPT-OUT CUSTOMER
# ======================================


def test_opted_out_customer():

    mock_response = create_mock_response()

    mock_response.visits[0].do_not_call = True

    with patch(SERVICE_PATH) as service:

        service.return_value.get_tomorrow_visits.return_value = mock_response

        response = client.get("/api/visits/tomorrow")

        visit = response.json()["visits"][0]

        assert visit["do_not_call"] is True


# ======================================
# TEST 8: OPENAPI REGISTRATION
# ======================================


def test_openapi_registration():

    response = client.get("/openapi.json")

    assert response.status_code == 200

    assert "/api/visits/tomorrow" in response.json()["paths"]
