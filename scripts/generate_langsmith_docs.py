import json
from pathlib import Path

DOCS_DIRECTORY = Path("docs/langsmith")

SUCCESS_REPORT = DOCS_DIRECTORY / "successful_trace.json"
FAILURE_REPORT = DOCS_DIRECTORY / "failed_trace.json"
OUTPUT_FILE = DOCS_DIRECTORY / "README.md"


def load_report(path):

    if not path.exists():
        raise FileNotFoundError(f"Missing trace report: {path}")

    return json.loads(path.read_text(encoding="utf-8"))


def main():

    success = load_report(SUCCESS_REPORT)
    failure = load_report(FAILURE_REPORT)

    document = f"""# LangSmith Observability

## 1. Overview

Shramii Voice AI Agent integrates LangSmith for monitoring
LangChain model invocations, LangGraph workflows,
structured extraction, execution latency and runtime errors.

## 2. Successful Trace

| Metric | Value |
|---|---|
| Project | {success["project"]} |
| Simulation ID | {success["simulation_id"]} |
| Trace ID | {success["trace_id"]} |
| Status | Successful |
| Duration | {success["duration_seconds"]} seconds |
| Total spans | {success["total_spans"]} |
| LLM calls | {success["llm_calls"]} |
| Error spans | {success["error_spans"]} |

[View successful trace]({success["trace_url"]})

## 3. Failed Trace

During an earlier integration run, the external LLM
provider encountered execution failures.

The application handled affected conversations through
human handoff instead of making unsupported decisions.

| Metric | Value |
|---|---|
| Simulation ID | {failure["simulation_id"]} |
| Trace ID | {failure["trace_id"]} |
| Failed run ID | {failure["failed_run_id"]} |
| Failed component | {failure["failed_run_name"]} |
| Error category | {failure["error_category"]} |
| Parent status | {failure["root_status"]} |
| Total spans | {failure["total_spans"]} |
| Failed spans | {failure["failed_spans"]} |

[View parent trace]({failure["trace_url"]})

[View failed execution]({failure["failed_run_url"]})

## 4. Failure Handling

The failure recovery workflow follows these steps:

1. Receive customer response.
2. Invoke the LLM for structured extraction.
3. Handle external provider errors.
4. Attempt configured retries.
5. Escalate unresolved failures to human handoff.
6. Preserve the existing appointment.
7. Persist relevant audit records.

## 5. Reliability Improvement

A shared in-memory rate limiter was introduced to
reduce request bursts and provider rate-limit errors.

| Configuration | Value |
|---|---|
| Observed provider quota | 15 requests/minute |
| Application target | 9 model invocations/minute |
| Requests per second | 0.15 |
| Maximum bucket size | 1 |

### Integration Test Comparison

| Metric | Earlier Run | Successful Rerun |
|---|---:|---:|
| Total checks | 42 | 42 |
| Passed | 37 | 42 |
| Failed | 5 | 0 |
| Pass rate | 88.1% | 100% |

## 6. Limitations

- Rate limiting is process-local.
- SDK retries may generate additional requests.
- External provider outages remain possible.
- Failed child spans can exist within completed workflows.
- Private trace links may require workspace access.
- All customer data used in the simulation is synthetic.

## 7. Dashboard Evidence

"""

    screenshots = {
        "successful_trace.png": "Successful Workflow",
        "llm_execution.png": "LLM Execution",
        "graph_execution.png": "LangGraph Execution",
        "failed_trace.png": "Failed LLM Execution",
        "rate_limit_error.png": "Rate Limit Error",
        "failure_recovery.png": "Failure Recovery",
    }

    for filename, title in screenshots.items():

        path = DOCS_DIRECTORY / "screenshots" / filename

        if path.exists():

            document += f"### {title}\n\n" f"![{title}](screenshots/{filename})\n\n"

        else:

            print(f"[WARNING] Missing screenshot: {filename}")

    OUTPUT_FILE.write_text(document, encoding="utf-8")

    print(f"\nDocumentation generated: {OUTPUT_FILE}")
    print("LANGSMITH DOCUMENTATION COMPLETE")


if __name__ == "__main__":

    main()
