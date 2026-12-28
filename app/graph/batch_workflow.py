import logging

from uuid import uuid4

from langsmith import traceable

from app.graph.state import create_initial_state

from app.graph.workflow import execute_customer_graph

from app.database.postgres import SessionLocal

from app.repositories.visit_repository import VisitRepository

from app.services.decision_service import DecisionService
from app.services.schedule_service import ScheduleService
from app.services.scenario_service import ScenarioService

from app.schemas.simulation import (
    CustomerScenario,
    CustomerWorkflowResult,
    SimulationResult,
)

from app.schemas.decision import BatchDecisionInput, WaitingListInput

logger = logging.getLogger(__name__)


class BatchWorkflow:

    def __init__(
        self,
        scenario_service=None,
        decision_service=None,
        schedule_service=None,
        customer_graph=None,
    ):

        self.scenario_service = scenario_service or ScenarioService()

        self.decision_service = decision_service or DecisionService()

        self.schedule_service = schedule_service or ScheduleService()

        self.customer_graph = customer_graph

    # ======================================
    # GENERATE UNIQUE RUN ID
    # ======================================

    @staticmethod
    def generate_run_id() -> str:

        return f"SIM-{uuid4().hex[:12].upper()}"

    # ======================================
    # LOAD TOMORROW'S APPOINTMENTS
    # ======================================

    @staticmethod
    def get_tomorrow_visit_ids() -> list[int]:

        with SessionLocal() as session:

            repository = VisitRepository(session)

            visits = repository.get_tomorrow_visits()

            return sorted(
                [visit.id for visit in visits if visit.status in {"booked", "pending"}]
            )

    # ======================================
    # VALIDATE SCENARIO COVERAGE
    # ======================================

    @staticmethod
    def validate_coverage(visit_ids, scenario):

        expected = set(visit_ids)

        provided = {item.visit_id for item in scenario.visits}

        missing = expected - provided

        unexpected = provided - expected

        if missing:

            raise ValueError(f"Missing scenarios for visits: " f"{sorted(missing)}")

        if unexpected:

            raise ValueError(f"Unexpected scenario visit IDs: " f"{sorted(unexpected)}")

    # ======================================
    # EXECUTE INDIVIDUAL CUSTOMER GRAPH
    # ======================================

    @traceable(name="batch.customer_workflow", run_type="chain")
    def process_customer(
        self, run_id: str, scenario: CustomerScenario
    ) -> CustomerWorkflowResult:

        try:

            state = create_initial_state(
                run_id=run_id,
                visit_id=scenario.visit_id,
                call_responses=scenario.call_responses,
                detail_responses=scenario.detail_responses,
                alternative_responses=(scenario.alternative_responses),
            )

            final_state = execute_customer_graph(state, graph=self.customer_graph)

            decision = final_state["decision_input"]

            completed = final_state["completed"] and decision is not None

            errors = list(final_state["errors"])

            if decision is None:

                errors.append("Customer workflow produced no decision")

            return CustomerWorkflowResult(
                visit_id=scenario.visit_id,
                customer_id=final_state["customer_id"],
                scenario=scenario.scenario,
                completed=completed,
                decision=decision,
                visited_nodes=final_state["visited_nodes"],
                human_handoff=final_state["human_handoff"],
                errors=errors,
            )

        except Exception as exc:

            logger.exception("Customer workflow failed for visit %s", scenario.visit_id)

            return CustomerWorkflowResult(
                visit_id=scenario.visit_id,
                scenario=scenario.scenario,
                completed=False,
                human_handoff=True,
                errors=[f"Customer workflow failed: " f"{type(exc).__name__}"],
            )

    # ======================================
    # COMPLETE BATCH SIMULATION
    # ======================================

    @traceable(
        name="shramii.batch_simulation",
        run_type="chain",
        tags=["shramii", "batch", "simulation"],
    )
    def execute(self, scenario_path=None, run_id=None) -> SimulationResult:

        run_id = run_id or self.generate_run_id()

        scenario = self.scenario_service.load(scenario_path)

        schedule_date = self.schedule_service.get_tomorrow_date()

        result = SimulationResult(
            run_id=run_id,
            scenario_name=scenario.name,
            schedule_date=schedule_date,
            total_customers=len(scenario.visits),
        )

        try:

            # Validate dataset before calling customers.

            visit_ids = self.get_tomorrow_visit_ids()

            self.validate_coverage(visit_ids, scenario)

            # ======================================
            # PHASE A: CUSTOMER INTERACTIONS
            # ======================================

            decisions = []

            for customer_scenario in sorted(
                scenario.visits, key=lambda item: item.visit_id
            ):

                print(
                    f"\nProcessing visit "
                    f"{customer_scenario.visit_id}: "
                    f"{customer_scenario.scenario}"
                )

                customer_result = self.process_customer(run_id, customer_scenario)

                result.customer_results.append(customer_result)

                for error in customer_result.errors:

                    result.errors.append(
                        f"Visit {customer_result.visit_id}: " f"{error}"
                    )

                if customer_result.completed:

                    result.completed_workflows += 1

                    decisions.append(customer_result.decision)

                    print(f"Intent: " f"{customer_result.decision.intent.value}")

                else:

                    result.failed_workflows += 1

                    print("Workflow failed")

                print("Path: " + " -> ".join(customer_result.visited_nodes))

            # ======================================
            # PHASE B: VALIDATE COLLECTED DECISIONS
            # ======================================

            if result.failed_workflows > 0:

                result.errors.append(
                    "Scheduling aborted because one or more "
                    "customer workflows failed"
                )

                return result

            # ======================================
            # PHASE C: PREPARE WAITING LIST RESPONSES
            # ======================================

            waiting_responses = [
                WaitingListInput(
                    run_id=run_id,
                    waiting_list_id=item.waiting_list_id,
                    response=item.response,
                )
                for item in scenario.waiting_list_responses
            ]

            # ======================================
            # PHASE D: EXECUTE BATCH SCHEDULING
            # ======================================

            batch_request = BatchDecisionInput(
                run_id=run_id,
                schedule_date=schedule_date,
                decisions=decisions,
                waiting_list_responses=waiting_responses,
            )

            print("\nExecuting batch scheduling...")

            batch_result = self.decision_service.execute(batch_request)

            result.batch_result = batch_result

            result.errors.extend(batch_result.errors)

            # ======================================
            # PHASE E: FETCH FINAL SCHEDULE
            # ======================================

            result.final_schedule = self.schedule_service.get_schedule(schedule_date)

            result.success = not result.errors

            return result

        except Exception as exc:

            logger.exception("Batch simulation failed")

            result.errors.append(
                f"Batch simulation failed: " f"{type(exc).__name__}: {exc}"
            )

            return result
