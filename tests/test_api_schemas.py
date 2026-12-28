import pytest

from pydantic import ValidationError

from app.schemas.api import (
    BatchSimulationRequest,
    IndividualSimulationRequest,
    ErrorResponse,
)


def test_default_batch_request():

    request = BatchSimulationRequest()

    assert request.scenario_name == "default"


def test_invalid_scenario_name():

    with pytest.raises(ValidationError):

        BatchSimulationRequest(scenario_name="unknown")


def test_path_traversal_rejected():

    with pytest.raises(ValidationError):

        BatchSimulationRequest(scenario_name="../../.env")


def test_confirmation_request():

    request = IndividualSimulationRequest(
        call_responses=["1"],
        detail_responses=["My AC is not cooling.", "Near C21 Mall.", "9 AM is fine."],
    )

    assert request.call_responses == ["1"]

    assert len(request.detail_responses) == 3


def test_no_answer_request():

    request = IndividualSimulationRequest(call_responses=[None])

    assert request.call_responses == [None]


def test_empty_call_responses():

    with pytest.raises(ValidationError):

        IndividualSimulationRequest(call_responses=[])


def test_maximum_call_attempts():

    with pytest.raises(ValidationError):

        IndividualSimulationRequest(call_responses=["7", "7", "7", "1"])


def test_maximum_detail_responses():

    with pytest.raises(ValidationError):

        IndividualSimulationRequest(call_responses=["1"], detail_responses=["test"] * 9)


def test_maximum_alternative_responses():

    with pytest.raises(ValidationError):

        IndividualSimulationRequest(
            call_responses=["3"], alternative_responses=["test"] * 3
        )


def test_default_response_lists():

    request = IndividualSimulationRequest(call_responses=["2"])

    assert request.detail_responses == []

    assert request.alternative_responses == []


def test_error_response():

    response = ErrorResponse(message="Visit not found", error_code="VISIT_NOT_FOUND")

    assert response.success is False

    assert response.error_code == "VISIT_NOT_FOUND"
