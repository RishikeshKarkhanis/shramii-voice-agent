import json
from pathlib import Path


DOCS_DIRECTORY = Path("docs/langsmith")

SUCCESS_REPORT = DOCS_DIRECTORY / "successful_trace.json"

FAILURE_REPORT = DOCS_DIRECTORY / "failed_trace.json"

OUTPUT_FILE = DOCS_DIRECTORY / "README.md"


def load_report(path):

    if not path.exists():

        raise FileNotFoundError(
            f"Missing trace report: {path}"
        )

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def main():

    success = load_report(SUCCESS_REPORT)

    failure = load_report(FAILURE_REPORT)

    document = f"""# LangSmith Observability

## 1. Overview

Shramii Voice AI Agent uses LangSmith to monitor
LangChain model invocations, LangGraph workflows,
agent execution, latency and runtime failures.

LangSmith provides visibility into:

- Customer conversation workflows
- Structured information extraction
- LLM inputs and outputs
- RAG retrieval and response generation
- Conditional graph routing
- Scheduling decisions
- Human handoff mechanisms
- External service failures

## 2. Configuration

| Parameter | Value |
|---|---|
| Project | {success["project"]} |
| Framework | LangChain and LangGraph |
| Tracing | Enabled |
| LLM Provider | Google Gemini |

Credentials are managed through environment variables
and are excluded from version control.

## 3. Successful Trace

The successful trace represents a complete batch
simulation involving ten original customer appointments.

| Metric | Value |
|---|---|
| Simulation ID | {success["simulation_id"]} |
| Trace ID | {success["trace_id"]} |
| Status | Successful |
| Duration | {success["duration_seconds"]} seconds |
| Total spans | {success["total_spans"]} |
| LLM calls | {success["llm_calls"]} |
| Error spans | {success["error_spans"]} |

[View successful trace]({success["trace_url"]})

### Verified Business Outcomes

- 10 customer workflows completed
- 2 appointments confirmed
- 2 appointments cancelled
- 1 appointment rescheduled
- 1 appointment pending
- 1 customer opted out
- 3 human handoffs
- 3 waiting-list allocations
- 11 final scheduled appointments
- No double bookings

### Integration Results

All 42 live API integration checks passed.

## 4. Failed Trace

During an earlier integration run, the external
LLM provider encountered request rate-limit errors.

The application captured these failures and
escalated affected conversations to human handoff.

| Metric | Value |
|---|---|
| Simulation ID | {failure["simulation_id"]} |
| Trace ID | {failure["trace_id"]} |
| Failed run ID | {failure["failed_run_id"]} |
| Failed component | {failure["failed_run_name"]} |
| Error category | {failure["error_category"]} |
| Parent workflow status | {failure["root_status"]} |
| Total spans | {failure["total_spans"]} |
| Failed spans | {failure["failed_spans"]} |

[View parent trace]({failure["trace_url"]})

[View failed execution]({failure["failed_run_url"]})

## 5. Failure Handling

```mermaid
flowchart TD
    A[Customer Response] --> B[Detail Agent]
    B --> C[LLM Invocation]
    C --> D{{Execution Successful?}}
    D -->|Yes| E[Structured Extraction]
    D -->|No| F[Retry Mechanism]
    F --> G{{Retry Successful?}}
    G -->|Yes| E
    G -->|No| H[Human Handoff]
    H --> I[Preserve Existing Booking]
    I --> J[Persist Audit Logs]
    E --> K[Decision Agent]