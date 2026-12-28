# Shramii Voice AI Agent — Test Report

Generated at: 2026-12-28T18:35:16.616777+00:00

## 1. Testing Overview

The application is validated through automated
regression tests, live API integration tests,
database verification, assignment-specific
scenarios and critical scheduling checks.

## 2. Test Summary

| Test Suite | Passed | Failed | Status | Evidence |
|---|---:|---:|---|---|
| Regression and dataset tests | 323 | 0 | PASS | [regression_test_results.txt](regression_test_results.txt) |
| Live API integration | 42 | 0 | PASS | [api_integration_results.txt](api_integration_results.txt) |
| Database verification | 31 | 0 | PASS | [integration_test_results.txt](integration_test_results.txt) |
| Assignment scenarios | 8 | 0 | PASS | [assignment_test_results.json](assignment_test_results.json) |
| Critical case validation | 17 | 0 | PASS | [critical_case_results.txt](critical_case_results.txt) |

## 3. Aggregate Results

- Recorded passing checks: 421
- Recorded failing checks: 0
- Unverified test suites: 0

These counts represent checks across different
testing layers and may include overlapping coverage.

## 4. Mandatory Assignment Scenarios

Simulation ID: `SIM-6F93B8B15318`

| ID | Scenario | Expected | Actual | Status |
|---|---|---|---|---|
| TC-01 | Invalid DTMF input | Reject 7 and accept subsequent valid input | Responses: ['7', '1']; Decision: confirmed | PASS |
| TC-02 | Customer does not answer | Pending appointment with original booking retained | pending | PASS |
| TC-03 | Customer confirms and later cancels | Recognize changed intent and cancel appointment | cancelled | PASS |
| TC-04 | Ambiguous preferred time | Escalate unresolved ambiguity | ambiguous_response | PASS |
| TC-05 | Unavailable requested time | Allocate an alternative slot instead of 12 PM | Assigned time: 11:00:00 | PASS |
| TC-06 | Customer reports burning smell | Urgent safety handoff with high priority | Category: urgent_safety; Priority: high | PASS |
| TC-07 | Unknown repair cost | RAG lookup followed by unknown FAQ escalation | unknown_faq | PASS |
| TC-08 | Customer requests no further calls | Enable do-not-call without releasing booking | Action: opted_out; Do not call: True | PASS |

## 5. Occupied-Slot Validation

The original batch scenario tests a non-working
requested slot.

A separate database-backed Decision Agent test
checks genuinely occupied working slots,
alternative availability and preservation of
the original appointment.

See [critical case results](critical_case_results.txt)
when available.

## 6. Training Dataset

The project includes 10 synthetic multilingual
customer response examples:

- English: 4
- Hindi: 3
- Hinglish: 3

The dataset is validated against the existing
Pydantic extraction schema.

Dataset validation is included in the regression
test suite.

[View training dataset](../data/training/customer_responses.jsonl)

## 7. Observability

Successful execution and external LLM failure
recovery are documented separately.

[LangSmith documentation](langsmith/README.md)

## 8. Testing Limitations

- Customer conversations use synthetic data.
- Real telephone calls are not performed.
- External LLM availability is not guaranteed.
- Dataset validation does not measure model accuracy.
- Historical database evidence depends on the
  retained simulation state.
- Test suites may contain overlapping checks.
