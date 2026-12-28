import argparse
import json
import sys

from pathlib import Path

from app.repositories.log_repository import LogRepository

REPORT_DIRECTORY = Path("data/reports")

OUTPUT_DIRECTORY = Path("docs")


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--run-id", required=True)

    args = parser.parse_args()

    run_id = args.run_id

    report_path = REPORT_DIRECTORY / f"{run_id}.json"

    report = json.loads(report_path.read_text(encoding="utf-8"))

    if not report.get("success"):

        raise RuntimeError("A successful simulation report is required")

    batch = report["batch_result"]

    decisions = {item["visit_id"]: item for item in batch["decisions"]}

    workflows = {item["visit_id"]: item for item in report["customer_results"]}

    logs = LogRepository().get_run_logs(run_id)

    handoffs = {item["visit_id"]: item for item in logs["human_handoffs"]}

    results = []

    def record(test_id, scenario, expected, actual, passed):

        result = {
            "test_id": test_id,
            "scenario": scenario,
            "expected": expected,
            "actual": actual,
            "passed": bool(passed),
        }

        results.append(result)

        status = "PASS" if passed else "FAIL"

        print(f"\n[{status}] {test_id}: {scenario}")

        print(f"Expected: {expected}")
        print(f"Actual  : {actual}")

    print("=" * 60)
    print("SHRAMII ASSIGNMENT TEST VERIFICATION")
    print("=" * 60)

    print(f"Simulation ID: {run_id}")

    # =========================================
    # TC-01: INVALID DTMF INPUT
    # =========================================

    calling_transcripts = [
        item
        for item in logs["transcripts"]
        if item["visit_id"] == 1 and item["agent"] == "calling_agent"
    ]

    customer_messages = [
        message["content"].strip()
        for transcript in calling_transcripts
        for message in transcript["messages"]
        if message["role"] == "customer"
    ]

    invalid_then_valid = (
        "7" in customer_messages
        and "1" in customer_messages
        and customer_messages.index("7") < customer_messages.index("1")
    )

    decision = decisions[1]

    record(
        "TC-01",
        "Invalid DTMF input",
        "Reject 7 and accept subsequent valid input",
        (f"Responses: {customer_messages}; " f"Decision: {decision['action']}"),
        invalid_then_valid and decision["action"] == "confirmed",
    )

    # =========================================
    # TC-02: NO ANSWER
    # =========================================

    decision = decisions[2]

    record(
        "TC-02",
        "Customer does not answer",
        "Pending appointment with original booking retained",
        decision["action"],
        decision["action"] == "pending" and decision.get("released_slot") is None,
    )

    # =========================================
    # TC-03: CHANGED CUSTOMER INTENT
    # =========================================

    decision = decisions[3]

    workflow = workflows[3]

    record(
        "TC-03",
        "Customer confirms and later cancels",
        "Recognize changed intent and cancel appointment",
        decision["action"],
        decision["action"] == "cancelled"
        and "detail" in workflow["visited_nodes"]
        and decision.get("released_slot") is not None,
    )

    # =========================================
    # TC-04: AMBIGUOUS PREFERRED TIME
    # =========================================

    decision = decisions[4]

    handoff = handoffs.get(4, {})

    record(
        "TC-04",
        "Ambiguous preferred time",
        "Escalate unresolved ambiguity",
        handoff.get("category", "missing"),
        decision["action"] == "human_handoff"
        and handoff.get("category") == "ambiguous_response"
        and decision.get("released_slot") is None,
    )

    # =========================================
    # TC-05: UNAVAILABLE REQUESTED SLOT
    # =========================================

    decision = decisions[5]

    assigned_slot = decision.get("assigned_slot") or {}

    assigned_time = assigned_slot.get("start_time")

    record(
        "TC-05",
        "Unavailable requested time",
        "Allocate an alternative slot instead of 12 PM",
        f"Assigned time: {assigned_time}",
        decision["action"] == "rescheduled"
        and assigned_time is not None
        and assigned_time != "12:00:00"
        and decision.get("released_slot") is not None,
    )

    # =========================================
    # TC-06: URGENT SAFETY ISSUE
    # =========================================

    decision = decisions[6]

    handoff = handoffs.get(6, {})

    record(
        "TC-06",
        "Customer reports burning smell",
        "Urgent safety handoff with high priority",
        (
            f"Category: {handoff.get('category')}; "
            f"Priority: {handoff.get('priority')}"
        ),
        decision["action"] == "human_handoff"
        and handoff.get("category") == "urgent_safety"
        and handoff.get("priority") == "high",
    )

    # =========================================
    # TC-07: UNKNOWN REPAIR COST
    # =========================================

    decision = decisions[7]

    workflow = workflows[7]

    handoff = handoffs.get(7, {})

    record(
        "TC-07",
        "Unknown repair cost",
        "RAG lookup followed by unknown FAQ escalation",
        handoff.get("category", "missing"),
        decision["action"] == "human_handoff"
        and "rag" in workflow["visited_nodes"]
        and handoff.get("category") == "unknown_faq",
    )

    # =========================================
    # TC-08: CUSTOMER OPT-OUT
    # =========================================

    decision = decisions[8]

    record(
        "TC-08",
        "Customer requests no further calls",
        "Enable do-not-call without releasing booking",
        (
            f"Action: {decision['action']}; "
            f"Do not call: {decision.get('do_not_call')}"
        ),
        decision["action"] == "opted_out"
        and decision.get("do_not_call") is True
        and decision.get("released_slot") is None,
    )

    # =========================================
    # FINAL SUMMARY
    # =========================================

    passed = sum(item["passed"] for item in results)

    failed = len(results) - passed

    print("\n" + "=" * 60)

    print("ASSIGNMENT TEST SUMMARY")

    print("=" * 60)

    print(f"Passed : {passed}")
    print(f"Failed : {failed}")
    print(f"Total  : {len(results)}")

    print("=" * 60)

    OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)

    output_path = OUTPUT_DIRECTORY / "assignment_test_results.json"

    output_path.write_text(
        json.dumps(
            {
                "simulation_id": run_id,
                "passed": passed,
                "failed": failed,
                "total": len(results),
                "results": results,
            },
            indent=4,
        ),
        encoding="utf-8",
    )

    print(f"\nReport saved: {output_path}")

    return failed == 0


if __name__ == "__main__":

    sys.exit(0 if main() else 1)
