import json
import re

from pathlib import Path
from datetime import datetime, timezone

DOCS = Path("docs")


def read_results(filename):

    path = DOCS / filename

    if not path.exists():

        return None

    return path.read_text(encoding="utf-8")


def parse_script_results(filename):

    content = read_results(filename)

    if content is None:

        return None

    passed = re.findall(r"Passed\s*:\s*(\d+)", content, re.IGNORECASE)

    failed = re.findall(r"Failed\s*:\s*(\d+)", content, re.IGNORECASE)

    if not passed or not failed:

        return None

    return {"passed": int(passed[-1]), "failed": int(failed[-1])}


def parse_pytest_results():

    content = read_results("regression_test_results.txt")

    if content is None:

        return None

    summaries = re.findall(r"^.*\bin\s+\d+(?:\.\d+)?s\b.*$", content, re.MULTILINE)

    if not summaries:

        return None

    summary = summaries[-1]

    passed = re.search(r"(\d+)\s+passed", summary)

    failed = re.search(r"(\d+)\s+failed", summary)

    errors = re.search(r"(\d+)\s+errors?\b", summary)

    if not passed and not failed and not errors:

        return None

    return {
        "passed": int(passed.group(1)) if passed else 0,
        "failed": (
            (int(failed.group(1)) if failed else 0)
            + (int(errors.group(1)) if errors else 0)
        ),
    }


def load_assignment_results():

    path = DOCS / "assignment_test_results.json"

    if not path.exists():

        return None

    return json.loads(path.read_text(encoding="utf-8"))


def main():

    assignment = load_assignment_results()

    suites = [
        (
            "Regression and dataset tests",
            parse_pytest_results(),
            "regression_test_results.txt",
        ),
        (
            "Live API integration",
            parse_script_results("api_integration_results.txt"),
            "api_integration_results.txt",
        ),
        (
            "Database verification",
            parse_script_results("integration_test_results.txt"),
            "integration_test_results.txt",
        ),
        ("Assignment scenarios", assignment, "assignment_test_results.json"),
        (
            "Critical case validation",
            parse_script_results("critical_case_results.txt"),
            "critical_case_results.txt",
        ),
    ]

    generated_at = datetime.now(timezone.utc).isoformat()

    document = f"""# Shramii Voice AI Agent — Test Report

Generated at: {generated_at}

## 1. Testing Overview

The application is validated through automated
regression tests, live API integration tests,
database verification, assignment-specific
scenarios and critical scheduling checks.

## 2. Test Summary

| Test Suite | Passed | Failed | Status | Evidence |
|---|---:|---:|---|---|
"""

    total_passed = 0

    total_failed = 0

    unverified = 0

    for name, result, filename in suites:

        if result is None:

            unverified += 1

            document += f"| {name} | - | - | " f"UNVERIFIED | {filename} |\n"

            continue

        passed = result["passed"]

        failed = result["failed"]

        total_passed += passed

        total_failed += failed

        status = "PASS" if failed == 0 and passed > 0 else "FAIL"

        document += (
            f"| {name} | {passed} | {failed} | "
            f"{status} | [{filename}]({filename}) |\n"
        )

    document += f"""
## 3. Aggregate Results

- Recorded passing checks: {total_passed}
- Recorded failing checks: {total_failed}
- Unverified test suites: {unverified}

These counts represent checks across different
testing layers and may include overlapping coverage.

## 4. Mandatory Assignment Scenarios

"""

    if assignment:

        document += f"Simulation ID: " f"`{assignment['simulation_id']}`\n\n"

        document += (
            "| ID | Scenario | Expected | Actual | Status |\n" "|---|---|---|---|---|\n"
        )

        def escape(value):

            return str(value).replace("|", "\\|").replace("\n", " ")

        for result in assignment["results"]:

            status = "PASS" if result["passed"] else "FAIL"

            document += (
                f"| {result['test_id']} "
                f"| {escape(result['scenario'])} "
                f"| {escape(result['expected'])} "
                f"| {escape(result['actual'])} "
                f"| {status} |\n"
            )

    else:

        document += "Assignment evidence unavailable.\n"

    document += """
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
"""

    output_path = DOCS / "TEST_REPORT.md"

    output_path.write_text(document, encoding="utf-8")

    print("=" * 60)
    print("FINAL TEST REPORT")
    print("=" * 60)

    print(f"Passing checks    : {total_passed}")
    print(f"Failing checks    : {total_failed}")
    print(f"Unverified suites : {unverified}")

    print(f"\nReport saved: {output_path}")

    if total_failed or unverified:

        print(
            "\n[WARNING] Review failed or unverified " "test suites before submission."
        )


if __name__ == "__main__":

    main()
