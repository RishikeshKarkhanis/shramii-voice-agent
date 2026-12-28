import json

from collections import Counter
from pathlib import Path

import pytest

from app.schemas.details import ExtractedRepairDetails

DATASET_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "training"
    / "customer_responses.jsonl"
)


@pytest.fixture(scope="module")
def records():

    with DATASET_PATH.open(encoding="utf-8") as file:

        return [json.loads(line) for line in file if line.strip()]


def test_dataset_exists():

    assert DATASET_PATH.is_file()


def test_dataset_record_count(records):

    assert len(records) == 10


def test_record_structure(records):

    for record in records:

        assert set(record.keys()) == {"input", "output"}

        assert isinstance(record["input"], str)

        assert isinstance(record["output"], dict)


def test_non_empty_inputs(records):

    for record in records:

        assert record["input"].strip()


def test_unique_inputs(records):

    inputs = [record["input"].strip().casefold() for record in records]

    assert len(inputs) == len(set(inputs))


def test_output_schema(records):

    for record in records:

        ExtractedRepairDetails.model_validate(record["output"])


def test_complete_output_fields(records):

    expected_fields = set(ExtractedRepairDetails.model_fields)

    for record in records:

        assert set(record["output"].keys()) == expected_fields


def test_language_distribution(records):

    distribution = Counter(record["output"]["language"] for record in records)

    assert distribution == {"english": 4, "hindi": 3, "hinglish": 3}


def test_intent_coverage(records):

    intents = {record["output"]["intent"] for record in records}

    assert {"confirm", "cancel", "reschedule", "opt_out", "continue"}.issubset(intents)


def test_urgent_safety_examples(records):

    urgent_records = [record for record in records if record["output"]["urgent"]]

    assert urgent_records

    for record in urgent_records:

        assert record["output"]["urgency_reason"]


def test_ambiguous_time_examples(records):

    ambiguous_records = [
        record for record in records if record["output"]["ambiguous_time"]
    ]

    assert ambiguous_records

    for record in ambiguous_records:

        assert record["output"]["preferred_time"] is None


def test_faq_examples(records):

    faq_records = [record for record in records if record["output"]["faq_question"]]

    assert faq_records

    for record in faq_records:

        assert record["output"]["faq_question"].strip()


def test_opt_out_examples(records):

    opt_out_records = [
        record for record in records if record["output"]["intent"] == "opt_out"
    ]

    assert opt_out_records

    for record in opt_out_records:

        assert record["output"]["preferred_time"] is None


def test_normalized_preferred_times(records):

    for record in records:

        details = ExtractedRepairDetails.model_validate(record["output"])

        raw_time = record["output"]["preferred_time"]

        if raw_time is not None:

            assert details.preferred_time is not None

            assert details.preferred_time.isoformat() == raw_time
