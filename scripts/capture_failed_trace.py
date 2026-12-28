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
    print("FAILED LANGSMITH TRACE")
    print("=" * 60)

    print(f"Project       : {PROJECT_NAME}")
    print(f"Simulation ID : {simulation_id}")

    # Find the original batch execution

    root_runs = client.list_runs(project_name=PROJECT_NAME, is_root=True, limit=100)

    selected_root = None

    for run in root_runs:

        payload = json.dumps(
            {"inputs": run.inputs, "outputs": run.outputs}, default=str
        )

        if simulation_id in payload:

            selected_root = run

            break

    if selected_root is None:

        raise RuntimeError("Matching simulation trace not found")

    # Retrieve all spans belonging to the trace

    spans = list(
        client.list_runs(project_name=PROJECT_NAME, trace_id=selected_root.trace_id)
    )

    failed_spans = [span for span in spans if span.error]

    if not failed_spans:

        raise RuntimeError("No failed spans found in this trace")

    print("\n=== FAILED SPANS ===")

    for index, span in enumerate(failed_spans, start=1):

        print(f"\nFailure {index}")

        print(f"Name   : {span.name}")
        print(f"Run ID : {span.id}")
        print(f"Type   : {span.run_type}")
        print(f"Error  : {str(span.error)[:300]}")

    # Prefer an actual failed LLM invocation

    selected_failure = next(
        (
            span
            for span in failed_spans
            if span.run_type == "llm" and "429" in str(span.error)
        ),
        failed_spans[0],
    )

    failure_url = client.get_run_url(run=selected_failure)

    root_url = client.get_run_url(run=selected_root)

    error_text = str(selected_failure.error)

    if "429" in error_text or "RESOURCE_EXHAUSTED" in error_text:

        error_category = "rate_limit"

    elif "503" in error_text:

        error_category = "service_unavailable"

    else:

        error_category = "execution_error"

    root_status = (
        "failed"
        if selected_root.error
        else "completed" if selected_root.end_time else "incomplete"
    )

    print("\n=== SELECTED FAILURE ===")

    print(f"Name     : {selected_failure.name}")
    print(f"Run ID   : {selected_failure.id}")
    print(f"Category : {error_category}")
    print(f"URL      : {failure_url}")

    report = {
        "simulation_id": simulation_id,
        "project": PROJECT_NAME,
        "trace_id": str(selected_root.trace_id),
        "root_run_id": str(selected_root.id),
        "root_status": root_status,
        "failed_run_id": str(selected_failure.id),
        "failed_run_name": selected_failure.name,
        "status": "failed",
        "error_category": error_category,
        "total_spans": len(spans),
        "failed_spans": len(failed_spans),
        "trace_url": root_url,
        "failed_run_url": failure_url,
    }

    REPORT_DIRECTORY.mkdir(parents=True, exist_ok=True)

    report_path = REPORT_DIRECTORY / "failed_trace.json"

    report_path.write_text(json.dumps(report, indent=4), encoding="utf-8")

    print(f"\nReport saved: {report_path}")

    print("\nFAILED TRACE CAPTURED")


if __name__ == "__main__":

    main()
