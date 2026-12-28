import argparse
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from langsmith import Client

load_dotenv()

PROJECT_NAME = os.getenv("LANGSMITH_PROJECT", "shramii-voice-agent")

REPORT_DIRECTORY = Path("docs/langsmith")


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--run-id", required=True)

    args = parser.parse_args()

    simulation_id = args.run_id

    client = Client()

    print("=" * 60)
    print("SUCCESSFUL LANGSMITH TRACE")
    print("=" * 60)

    print(f"Project       : {PROJECT_NAME}")
    print(f"Simulation ID : {simulation_id}")

    runs = client.list_runs(project_name=PROJECT_NAME, is_root=True, limit=100)

    selected_run = None

    for run in runs:

        if run.error or run.end_time is None:
            continue

        outputs = run.outputs or {}

        serialized = json.dumps(outputs, default=str)

        if simulation_id not in serialized:
            continue

        result = outputs.get("output", outputs)

        if not isinstance(result, dict):
            continue

        if result.get("success") is not True:
            continue

        if result.get("completed_workflows") != 10:
            continue

        selected_run = run

        break

    if selected_run is None:

        raise RuntimeError(
            "Matching successful batch trace not found. "
            "Inspect the LangSmith dashboard manually."
        )

    trace_url = client.get_run_url(run=selected_run)

    duration = (selected_run.end_time - selected_run.start_time).total_seconds()

    print("\n=== TRACE DETAILS ===")

    print(f"Name     : {selected_run.name}")
    print(f"Trace ID : {selected_run.id}")
    print(f"Status   : SUCCESS")
    print(f"Duration : {duration:.2f}s")
    print(f"URL      : {trace_url}")

    child_runs = list(
        client.list_runs(project_name=PROJECT_NAME, trace_id=selected_run.trace_id)
    )

    llm_runs = [run for run in child_runs if run.run_type == "llm"]

    failed_runs = [run for run in child_runs if run.error]

    print("\n=== TRACE STATISTICS ===")

    print(f"Total spans : {len(child_runs)}")
    print(f"LLM calls   : {len(llm_runs)}")
    print(f"Error spans : {len(failed_runs)}")

    report = {
        "simulation_id": simulation_id,
        "trace_id": str(selected_run.id),
        "project": PROJECT_NAME,
        "name": selected_run.name,
        "status": "success",
        "duration_seconds": round(duration, 2),
        "trace_url": trace_url,
        "total_spans": len(child_runs),
        "llm_calls": len(llm_runs),
        "error_spans": len(failed_runs),
    }

    REPORT_DIRECTORY.mkdir(parents=True, exist_ok=True)

    report_path = REPORT_DIRECTORY / "successful_trace.json"

    report_path.write_text(json.dumps(report, indent=4), encoding="utf-8")

    print(f"\nReport saved: {report_path}")

    print("\nSUCCESSFUL TRACE CAPTURED")


if __name__ == "__main__":

    main()
