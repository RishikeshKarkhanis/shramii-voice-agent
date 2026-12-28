import argparse
import json

from pathlib import Path
from collections import Counter

from sqlalchemy import text

from app.database.postgres import SessionLocal
from app.database.mongodb import get_collection


class SimulationVerifier:

    def __init__(self, run_id):

        self.run_id = run_id

        self.passed = 0
        self.failed = 0

    def check(self, condition, message):

        if condition:

            self.passed += 1

            print(f"[PASS] {message}")

        else:

            self.failed += 1

            print(f"[FAIL] {message}")

    # ======================================
    # VERIFY SIMULATION REPORT
    # ======================================

    def verify_report(self):

        print("\n1. SIMULATION REPORT")
        print("-" * 60)

        path = Path(f"data/reports/{self.run_id}.json")

        with path.open("r", encoding="utf-8") as file:

            report = json.load(file)

        self.check(report["success"], "Simulation completed successfully")

        self.check(
            report["completed_workflows"] == 10, "All 10 customer workflows completed"
        )

        self.check(report["failed_workflows"] == 0, "No failed customer workflows")

        batch = report["batch_result"]

        expected = {
            "total_confirmed": 2,
            "total_cancelled": 2,
            "total_rescheduled": 1,
            "total_pending": 1,
            "total_opted_out": 1,
            "total_handoffs": 3,
            "total_waitlist_allocated": 3,
        }

        for field, value in expected.items():

            self.check(
                batch[field] == value, f"{field}: {batch[field]} (expected {value})"
            )

        self.check(len(report["final_schedule"]) == 11, "11 final active appointments")

        return report

    # ======================================
    # VERIFY POSTGRESQL
    # ======================================

    def verify_postgres(self, schedule_date):

        print("\n2. POSTGRESQL VERIFICATION")
        print("-" * 60)

        with SessionLocal() as session:

            schedule = (
                session.execute(
                    text("""
                    SELECT *
                    FROM schedule_details
                    WHERE slot_date = :schedule_date
                    AND allocation_status = 'active'
                """),
                    {"schedule_date": schedule_date},
                )
                .mappings()
                .all()
            )

            self.check(len(schedule) == 11, "11 active appointments in PostgreSQL")

            slot_keys = [
                (row["technician_id"], row["slot_date"], row["start_time"])
                for row in schedule
            ]

            self.check(
                len(slot_keys) == len(set(slot_keys)), "No technician double bookings"
            )

            visit_ids = [row["visit_id"] for row in schedule]

            self.check(
                len(visit_ids) == len(set(visit_ids)),
                "No duplicate active visit allocations",
            )

            self.check(
                all(row["visit_status"] != "cancelled" for row in schedule),
                "Cancelled appointments have no active slots",
            )

            # Verify persisted call responses.

            calls = (
                session.execute(
                    text("""
                    SELECT visit_id, intent, raw_response
                    FROM call_responses
                    WHERE run_id = :run_id
                    ORDER BY visit_id, attempt_number
                """),
                    {"run_id": self.run_id},
                )
                .mappings()
                .all()
            )

            self.check(len(calls) == 11, f"{len(calls)} call responses persisted")

            self.check(
                len({row["visit_id"] for row in calls}) == 10,
                "Call responses recorded for all 10 visits",
            )

            self.check(
                any(
                    row["visit_id"] == 1 and row["intent"] == "invalid" for row in calls
                ),
                "Invalid DTMF response persisted",
            )

            self.check(
                any(
                    row["visit_id"] == 2 and row["intent"] == "no_answer"
                    for row in calls
                ),
                "No-answer response persisted",
            )

            # Verify opt-out preference.

            opt_out = session.execute(text("""
                    SELECT do_not_call
                    FROM customers
                    WHERE id = 8
                """)).scalar_one()

            self.check(opt_out is True, "Customer opt-out preference persisted")

            # Verify waiting-list allocation.

            allocated = session.execute(
                text("""
                    SELECT COUNT(*)
                    FROM waiting_list
                    WHERE status = 'allocated'
                    AND preferred_date = :schedule_date
                """),
                {"schedule_date": schedule_date},
            ).scalar_one()

            self.check(allocated == 3, "Three waiting-list customers allocated")

            remaining = session.execute(
                text("""
                    SELECT COUNT(*)
                    FROM waiting_list
                    WHERE status = 'waiting'
                    AND preferred_date = :schedule_date
                """),
                {"schedule_date": schedule_date},
            ).scalar_one()

            self.check(remaining == 1, "One customer remains on waiting list")

    # ======================================
    # VERIFY MONGODB
    # ======================================

    def verify_mongodb(self):

        print("\n3. MONGODB VERIFICATION")
        print("-" * 60)

        query = {"run_id": self.run_id}

        transcripts = get_collection("call_transcripts")

        extracted = get_collection("extracted_details")

        decisions = get_collection("decision_logs")

        handoffs = get_collection("human_handoffs")

        waiting_logs = get_collection("waiting_list_logs")

        calling_count = transcripts.count_documents({**query, "agent": "calling_agent"})

        detail_count = transcripts.count_documents({**query, "agent": "detail_agent"})

        self.check(calling_count == 10, f"{calling_count} calling transcripts saved")

        self.check(detail_count == 7, f"{detail_count} detail transcripts saved")

        extracted_count = extracted.count_documents(query)

        self.check(
            extracted_count == 7, f"{extracted_count} extracted JSON documents saved"
        )

        decision_count = decisions.count_documents(query)

        self.check(decision_count == 10, f"{decision_count} decision logs saved")

        handoff_count = handoffs.count_documents(query)

        self.check(handoff_count == 3, f"{handoff_count} human handoffs saved")

        waiting_count = waiting_logs.count_documents(
            {**query, "decision": "waitlist_allocated"}
        )

        self.check(
            waiting_count == 3, f"{waiting_count} waiting-list allocations logged"
        )

        # Verify urgent safety escalation.

        urgent = handoffs.find_one(
            {**query, "visit_id": 6, "category": "urgent_safety", "priority": "high"}
        )

        self.check(urgent is not None, "Burning smell escalated with high priority")

        # Verify unknown FAQ escalation.

        unknown_faq = handoffs.find_one(
            {**query, "visit_id": 7, "category": "unknown_faq"}
        )

        self.check(unknown_faq is not None, "Unknown repair cost escalated correctly")

        # Verify ambiguous response escalation.

        ambiguous = handoffs.find_one(
            {**query, "visit_id": 4, "category": "ambiguous_response"}
        )

        self.check(
            ambiguous is not None, "Ambiguous preferred time escalated correctly"
        )

        # Print actual handoff records.

        print("\nHUMAN HANDOFF RECORDS")

        for document in handoffs.find(query):

            print(
                f"Visit {document['visit_id']} | "
                f"{document['category']} | "
                f"{document['priority']}"
            )

            print(f"Reason: {document['reason']}\n")

    # ======================================
    # EXECUTE VERIFICATION
    # ======================================

    def run(self):

        print("=" * 60)
        print("SHRAMII SIMULATION INTEGRATION VERIFICATION")
        print("=" * 60)

        print(f"Run ID: {self.run_id}")

        report = self.verify_report()

        self.verify_postgres(report["schedule_date"])

        self.verify_mongodb()

        print("\n" + "=" * 60)

        print(f"Passed: {self.passed}")
        print(f"Failed: {self.failed}")

        print("=" * 60)

        if self.failed == 0:

            print("ALL INTEGRATION CHECKS PASSED")

        else:

            print("INTEGRATION VERIFICATION FAILED")

        return self.failed == 0


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--run-id", required=True)

    args = parser.parse_args()

    verifier = SimulationVerifier(args.run_id)

    return 0 if verifier.run() else 1


if __name__ == "__main__":

    raise SystemExit(main())
