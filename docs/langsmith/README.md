# LangSmith Observability

## 1. Overview

Shramii Voice AI Agent integrates LangSmith for monitoring
LangChain model invocations, LangGraph workflows,
structured extraction, execution latency and runtime errors.

## 2. Successful Trace

| Metric | Value |
|---|---|
| Project | shramii-voice-agent |
| Simulation ID | SIM-6F93B8B15318 |
| Trace ID | 01a2bde1-31d0-7cf6-88c9-37f7dc075915 |
| Status | Successful |
| Duration | 144.16 seconds |
| Total spans | 389 |
| LLM calls | 19 |
| Error spans | 0 |

[View successful trace](https://aws.smith.langchain.com/o/221519a2-a9e9-4d9d-881e-2b01c9e7adfc/projects/p/cfd93ee5-ea18-4e84-a169-aa79a80014e0/r/01a2bde1-31d0-7cf6-88c9-37f7dc075915?poll=true)

## 3. Failed Trace

During an earlier integration run, the external LLM
provider encountered execution failures.

The application handled affected conversations through
human handoff instead of making unsupported decisions.

| Metric | Value |
|---|---|
| Simulation ID | SIM-32FD1E6CB29A |
| Trace ID | 01a2bdde-1944-7d2e-9ab5-21d83c6b24cd |
| Failed run ID | 01a2bddf-00dc-7152-a7b9-b9ebe15045c0 |
| Failed component | ChatGoogleGenerativeAI |
| Error category | rate_limit |
| Parent status | completed |
| Total spans | 362 |
| Failed spans | 9 |

[View parent trace](https://aws.smith.langchain.com/o/221519a2-a9e9-4d9d-881e-2b01c9e7adfc/projects/p/cfd93ee5-ea18-4e84-a169-aa79a80014e0/r/01a2bdde-1944-7d2e-9ab5-21d83c6b24cd?poll=true)

[View failed execution](https://aws.smith.langchain.com/o/221519a2-a9e9-4d9d-881e-2b01c9e7adfc/projects/p/cfd93ee5-ea18-4e84-a169-aa79a80014e0/r/01a2bddf-00dc-7152-a7b9-b9ebe15045c0?poll=true)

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

