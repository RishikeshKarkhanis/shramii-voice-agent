import argparse
import json

from pathlib import Path

from app.graph.batch_workflow import BatchWorkflow


def print_summary(result):

    print("\n" + "=" * 65)
    print("SHRAMII VOICE AI AGENT - SIMULATION REPORT")
    print("=" * 65)

    print(f"Run ID: {result.run_id}")

    print(f"Scenario: {result.scenario_name}")

    print(f"Schedule date: {result.schedule_date}")

    print(f"Total customers: {result.total_customers}")

    print(f"Completed workflows: " f"{result.completed_workflows}")

    print(f"Failed workflows: " f"{result.failed_workflows}")

    print(f"Success: {result.success}")

    # ======================================
    # CUSTOMER WORKFLOW RESULTS
    # ======================================

    print("\nCUSTOMER WORKFLOWS")
    print("-" * 65)

    for customer in result.customer_results:

        intent = customer.decision.intent.value if customer.decision else "failed"

        print(
            f"Visit {customer.visit_id:02d} | "
            f"{customer.scenario:25s} | "
            f"{intent}"
        )

        print("  Path: " + " -> ".join(customer.visited_nodes))

    # ======================================
    # SCHEDULING SUMMARY
    # ======================================

    if result.batch_result:

        batch = result.batch_result

        print("\nSCHEDULING SUMMARY")
        print("-" * 65)

        print(f"Confirmed: {batch.total_confirmed}")

        print(f"Cancelled: {batch.total_cancelled}")

        print(f"Rescheduled: {batch.total_rescheduled}")

        print(f"Pending: {batch.total_pending}")

        print(f"Opted out: {batch.total_opted_out}")

        print(f"Human handoffs: {batch.total_handoffs}")

        print(f"Waiting list allocated: " f"{batch.total_waitlist_allocated}")

        print(f"Released slots: " f"{len(batch.released_slots)}")

    # ======================================
    # FINAL TECHNICIAN SCHEDULE
    # ======================================

    print("\nFINAL TECHNICIAN SCHEDULE")
    print("-" * 65)

    current_technician = None

    for appointment in result.final_schedule:

        technician = appointment["technician_name"]

        if technician != current_technician:

            print(f"\nTechnician: {technician}")

            current_technician = technician

        print(
            f"  {appointment['start_time']} - "
            f"{appointment['end_time']} | "
            f"{appointment['customer_name']} | "
            f"{appointment['appliance']} | "
            f"{appointment['visit_status']}"
        )

    print(f"\nTotal appointments: " f"{len(result.final_schedule)}")

    # ======================================
    # ERRORS
    # ======================================

    if result.errors:

        print("\nERRORS")
        print("-" * 65)

        for error in result.errors:

            print(f"- {error}")

    print("\n" + "=" * 65)


def save_report(result):

    output_dir = Path("data/reports")

    output_dir.mkdir(parents=True, exist_ok=True)

    output_path = output_dir / f"{result.run_id}.json"

    output_path.write_text(
        json.dumps(result.model_dump(mode="json"), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print(f"\nReport saved to: {output_path}")


def main():

    parser = argparse.ArgumentParser(description="Run Shramii Voice AI simulation")

    parser.add_argument(
        "--scenario", default=None, help="Optional custom scenario JSON file"
    )

    args = parser.parse_args()

    workflow = BatchWorkflow()

    result = workflow.execute(scenario_path=args.scenario)

    print_summary(result)

    save_report(result)

    return 0 if result.success else 1


if __name__ == "__main__":

    raise SystemExit(main())
