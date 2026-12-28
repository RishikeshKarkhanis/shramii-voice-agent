from datetime import date
from unittest.mock import Mock

import pytest

from app.graph.batch_workflow import BatchWorkflow

from app.services.scenario_service import ScenarioService

from app.schemas.simulation import (
    SimulationScenario,
    CustomerScenario,
    CustomerWorkflowResult,
)

from app.schemas.decision import DecisionInput, DecisionIntent, BatchDecisionResult


def create_scenario():

    return SimulationScenario(
        name="Test Simulation",
        visits=[
            CustomerScenario(visit_id=1, scenario="confirmation", call_responses=["1"]),
            CustomerScenario(visit_id=2, scenario="cancellation", call_responses=["2"]),
        ],
    )


def create_customer_result(visit_id, completed=True):

    decision = None

    if completed:

        decision = DecisionInput(
            run_id="TEST-RUN",
            visit_id=visit_id,
            customer_id=visit_id,
            appliance="AC",
            intent=DecisionIntent.CONFIRM,
        )

    return CustomerWorkflowResult(
        visit_id=visit_id,
        scenario="test",
        completed=completed,
        decision=decision,
        visited_nodes=["calling", "decision"],
    )


def create_workflow():

    scenario_service = Mock()

    scenario_service.load.return_value = create_scenario()

    decision_service = Mock()

    decision_service.execute.return_value = BatchDecisionResult(
        run_id="TEST-RUN",
        schedule_date=date.today(),
        decisions=[],
        waiting_list_results=[],
    )

    schedule_service = Mock()

    schedule_service.get_tomorrow_date.return_value = date.today()

    schedule_service.get_schedule.return_value = []

    workflow = BatchWorkflow(
        scenario_service=scenario_service,
        decision_service=decision_service,
        schedule_service=schedule_service,
    )

    workflow.get_tomorrow_visit_ids = Mock(return_value=[1, 2])

    workflow.process_customer = Mock(
        side_effect=[create_customer_result(1), create_customer_result(2)]
    )

    return workflow


# ======================================
# TEST 1: SUCCESSFUL BATCH
# ======================================


def test_successful_batch():

    workflow = create_workflow()

    result = workflow.execute(run_id="TEST-RUN")

    assert result.success

    assert result.completed_workflows == 2

    assert result.failed_workflows == 0

    workflow.decision_service.execute.assert_called_once()


# ======================================
# TEST 2: COLLECT ALL DECISIONS
# ======================================


def test_collect_all_decisions():

    workflow = create_workflow()

    workflow.execute(run_id="TEST-RUN")

    request = workflow.decision_service.execute.call_args.args[0]

    assert len(request.decisions) == 2

    assert request.run_id == "TEST-RUN"


# ======================================
# TEST 3: ABORT ON CUSTOMER FAILURE
# ======================================


def test_abort_on_customer_failure():

    workflow = create_workflow()

    workflow.process_customer.side_effect = [
        create_customer_result(1),
        create_customer_result(2, completed=False),
    ]

    result = workflow.execute(run_id="TEST-RUN")

    assert not result.success

    assert result.failed_workflows == 1

    workflow.decision_service.execute.assert_not_called()


# ======================================
# TEST 4: MISSING VISIT SCENARIO
# ======================================


def test_missing_scenario():

    workflow = create_workflow()

    workflow.get_tomorrow_visit_ids.return_value = [1, 2, 3]

    result = workflow.execute(run_id="TEST-RUN")

    assert not result.success

    workflow.process_customer.assert_not_called()

    workflow.decision_service.execute.assert_not_called()


# ======================================
# TEST 5: UNEXPECTED VISIT SCENARIO
# ======================================


def test_unexpected_scenario():

    workflow = create_workflow()

    workflow.get_tomorrow_visit_ids.return_value = [1]

    result = workflow.execute(run_id="TEST-RUN")

    assert not result.success

    workflow.process_customer.assert_not_called()


# ======================================
# TEST 6: SCHEDULING FAILURE
# ======================================


def test_scheduling_failure():

    workflow = create_workflow()

    workflow.decision_service.execute.side_effect = RuntimeError("Database unavailable")

    result = workflow.execute(run_id="TEST-RUN")

    assert not result.success

    assert result.batch_result is None

    assert result.errors


# ======================================
# TEST 7: AUDIT FAILURE
# ======================================


def test_audit_failure():

    workflow = create_workflow()

    batch = workflow.decision_service.execute.return_value

    batch.errors = ["MongoDB audit persistence failed"]

    result = workflow.execute(run_id="TEST-RUN")

    assert not result.success

    assert result.batch_result is not None

    assert "MongoDB audit persistence failed" in result.errors


# ======================================
# TEST 8: UNIQUE RUN IDS
# ======================================


def test_unique_run_ids():

    first = BatchWorkflow.generate_run_id()

    second = BatchWorkflow.generate_run_id()

    assert first != second

    assert first.startswith("SIM-")


# ======================================
# TEST 9: DUPLICATE SCENARIO VALIDATION
# ======================================


def test_duplicate_scenario():

    scenario = create_scenario()

    scenario.visits.append(scenario.visits[0])

    with pytest.raises(ValueError, match="Duplicate visit"):

        ScenarioService.validate(scenario)


# ======================================
# TEST 10: FINAL SCHEDULE RETRIEVAL
# ======================================


def test_final_schedule_retrieval():

    workflow = create_workflow()

    workflow.schedule_service.get_schedule.return_value = [
        {"visit_id": 1, "technician_name": "Rajesh Sharma"}
    ]

    result = workflow.execute(run_id="TEST-RUN")

    assert len(result.final_schedule) == 1

    workflow.schedule_service.get_schedule.assert_called_once()
