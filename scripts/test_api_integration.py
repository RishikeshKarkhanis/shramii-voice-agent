import sys

import httpx

BASE_URL = "http://127.0.0.1:8000/api"

passed = 0
failed = 0


def check(name, condition):

    global passed, failed

    if condition:

        passed += 1
        print(f"[PASS] {name}")

    else:

        failed += 1
        print(f"[FAIL] {name}")


def main():

    with httpx.Client(base_url=BASE_URL, timeout=600.0) as client:

        # ==================================
        # 1. APPLICATION HEALTH
        # ==================================

        print("\n=== APPLICATION HEALTH ===")

        response = client.get("/health")

        check("Application is healthy", response.status_code == 200)

        response = client.get("/health/services")

        check("External services are healthy", response.status_code == 200)

        # ==================================
        # 2. TOMORROW'S VISITS
        # ==================================

        print("\n=== TOMORROW'S VISITS ===")

        response = client.get("/visits/tomorrow")

        response.raise_for_status()

        visits = response.json()

        check("Tomorrow's visits endpoint", response.status_code == 200)

        check("10 original appointments available", visits["total_visits"] == 10)

        check(
            "All appointments initially booked",
            all(visit["status"] == "booked" for visit in visits["visits"]),
        )

        if visits["total_visits"] != 10 or not all(
            visit["status"] == "booked" for visit in visits["visits"]
        ):

            raise RuntimeError("Fresh mock database required")

        # ==================================
        # 3. BATCH SIMULATION
        # ==================================

        print("\n=== BATCH SIMULATION ===")

        response = client.post("/simulation/run", json={"scenario_name": "default"})

        result = response.json()

        check("Batch simulation HTTP response", response.status_code == 200)

        check("Batch simulation successful", result.get("success") is True)

        if not result.get("success"):

            print(result.get("errors"))

            raise RuntimeError("Batch simulation failed")

        run_id = result["run_id"]

        print(f"\nRun ID: {run_id}")

        check("10 customer workflows completed", result["completed_workflows"] == 10)

        check("No failed customer workflows", result["failed_workflows"] == 0)

        batch = result["batch_result"]

        expected_counts = {
            "total_confirmed": 2,
            "total_cancelled": 2,
            "total_rescheduled": 1,
            "total_pending": 1,
            "total_opted_out": 1,
            "total_handoffs": 3,
            "total_waitlist_allocated": 3,
        }

        for field, expected in expected_counts.items():

            check(f"{field} == {expected}", batch.get(field) == expected)

        # ==================================
        # 4. FINAL TECHNICIAN SCHEDULE
        # ==================================

        print("\n=== TECHNICIAN SCHEDULE ===")

        response = client.get("/schedule/tomorrow")

        response.raise_for_status()

        schedule = response.json()

        check("Schedule endpoint successful", response.status_code == 200)

        check("3 technicians in final schedule", schedule["total_technicians"] == 3)

        check("11 final appointments", schedule["total_appointments"] == 11)

        occupied_slots = []

        visit_ids = []

        appointment_statuses = []

        for technician in schedule["technicians"]:

            for appointment in technician["appointments"]:

                occupied_slots.append(
                    (technician["technician_id"], appointment["start_time"])
                )

                visit_ids.append(appointment["visit_id"])

                appointment_statuses.append(appointment["visit_status"])

        check(
            "No technician double bookings",
            len(occupied_slots) == len(set(occupied_slots)),
        )

        check("No duplicate visit allocations", len(visit_ids) == len(set(visit_ids)))

        check(
            "Cancelled appointments excluded", "cancelled" not in appointment_statuses
        )

        # ==================================
        # 5. HUMAN HANDOFFS
        # ==================================

        print("\n=== HUMAN HANDOFFS ===")

        response = client.get("/handoffs")

        response.raise_for_status()

        handoffs = response.json()["handoffs"]

        current_handoffs = [item for item in handoffs if item["run_id"] == run_id]

        check("Human handoff endpoint successful", response.status_code == 200)

        check("3 handoffs for current simulation", len(current_handoffs) == 3)

        categories = {item["category"] for item in current_handoffs}

        check("Urgent safety escalation exists", "urgent_safety" in categories)

        check("Unknown FAQ escalation exists", "unknown_faq" in categories)

        check(
            "Ambiguous response escalation exists", "ambiguous_response" in categories
        )

        check(
            "Urgent handoff has high priority",
            any(
                item["category"] == "urgent_safety" and item["priority"] == "high"
                for item in current_handoffs
            ),
        )

        # ==================================
        # 6. AUDIT LOGS
        # ==================================

        print("\n=== AUDIT LOGS ===")

        response = client.get(f"/logs/{run_id}")

        response.raise_for_status()

        logs = response.json()

        check("Audit logs endpoint successful", response.status_code == 200)

        calling_transcripts = [
            item for item in logs["transcripts"] if item["agent"] == "calling_agent"
        ]

        detail_transcripts = [
            item for item in logs["transcripts"] if item["agent"] == "detail_agent"
        ]

        check("10 calling transcripts", len(calling_transcripts) == 10)

        check("7 detail transcripts", len(detail_transcripts) == 7)

        check("7 extracted JSON documents", len(logs["extracted_details"]) == 7)

        check("10 decision logs", len(logs["decisions"]) == 10)

        check(
            "All decisions contain reasons",
            all(item.get("reason") for item in logs["decisions"]),
        )

        check("3 persisted human handoffs", len(logs["human_handoffs"]) == 3)

        allocated_waitlist = [
            item
            for item in logs["waiting_list_logs"]
            if item["decision"] == "waitlist_allocated"
        ]

        check("3 waiting-list allocation logs", len(allocated_waitlist) == 3)

        # ==================================
        # 7. FAILURE HANDLING
        # ==================================

        print("\n=== FAILURE HANDLING ===")

        response = client.get("/logs/NONEXISTENT-RUN")

        check("Unknown run returns HTTP 404", response.status_code == 404)

        response = client.post("/simulation/run", json={"scenario_name": "invalid"})

        check("Invalid scenario returns HTTP 422", response.status_code == 422)

        response = client.post(
            "/simulation/visit/999999", json={"call_responses": ["1"]}
        )

        check("Unknown visit returns HTTP 404", response.status_code == 404)

        response = client.post("/simulation/visit/1", json={"call_responses": ["1"]})

        check("Processed visit returns HTTP 409", response.status_code == 409)

        response = client.post("/simulation/run", json={"scenario_name": "default"})

        check("Repeated batch returns HTTP 409", response.status_code == 409)

        check(
            "Repeated batch executes no workflows",
            response.json().get("completed_workflows") == 0,
        )

        print(f"\nSuccessful simulation run: {run_id}")


if __name__ == "__main__":

    try:

        main()

    except Exception as exc:

        failed += 1

        print(f"\nIntegration test aborted: {exc}")

    finally:

        print("\n" + "=" * 50)

        print("API INTEGRATION TEST SUMMARY")

        print("=" * 50)

        print(f"Passed : {passed}")

        print(f"Failed : {failed}")

        print(f"Total  : {passed + failed}")

        print("=" * 50)

    sys.exit(0 if failed == 0 else 1)
