from pathlib import Path

from app.graph.batch_workflow import BatchWorkflow

from app.schemas.simulation import SimulationResult

from uuid import uuid4

from app.database.postgres import SessionLocal

from app.repositories.visit_repository import VisitRepository

from app.services.schedule_service import ScheduleService

from app.graph.state import create_initial_state

from app.graph.workflow import execute_customer_graph

from app.schemas.api import IndividualSimulationRequest, IndividualSimulationResponse


class VisitNotFoundError(Exception):
    pass


class VisitNotEligibleError(Exception):
    pass


class SimulationService:

    REPORT_DIRECTORY = Path(__file__).resolve().parents[2] / "data" / "reports"

    def __init__(self, workflow=None):

        self.workflow = workflow or BatchWorkflow()

    def save_report(self, result: SimulationResult) -> Path:

        self.REPORT_DIRECTORY.mkdir(parents=True, exist_ok=True)

        report_path = self.REPORT_DIRECTORY / f"{result.run_id}.json"

        report_path.write_text(result.model_dump_json(indent=2), encoding="utf-8")

        return report_path

    def run_batch(self) -> SimulationResult:

        result = self.workflow.execute()

        self.save_report(result)

        return result

    def validate_visit(self, visit_id: int):

        with SessionLocal() as session:

            repository = VisitRepository(session)

            visit = repository.get_by_id(visit_id)

            if visit is None:

                raise VisitNotFoundError(f"Visit {visit_id} was not found")

            tomorrow = ScheduleService.get_tomorrow_date()

            if visit.visit_date != tomorrow:

                raise VisitNotEligibleError("Visit is not scheduled for tomorrow")

            if visit.status not in ("booked", "pending"):

                raise VisitNotEligibleError(
                    f"Visit has already been processed: " f"{visit.status}"
                )

            if visit.customer.do_not_call:

                raise VisitNotEligibleError("Customer has opted out of calls")

            allocation = repository.get_active_allocation(visit_id)

            if allocation is None:

                raise VisitNotEligibleError("Visit has no active technician allocation")

    def run_individual(
        self, visit_id: int, request: IndividualSimulationRequest
    ) -> IndividualSimulationResponse:

        self.validate_visit(visit_id)

        run_id = f"SIM-{uuid4().hex[:12].upper()}"

        initial_state = create_initial_state(
            run_id=run_id,
            visit_id=visit_id,
            call_responses=request.call_responses,
            detail_responses=request.detail_responses,
            alternative_responses=request.alternative_responses,
        )

        final_state = execute_customer_graph(initial_state)

        completed = final_state.get("completed", False)

        decision = final_state.get("decision_input")

        errors = final_state.get("errors", [])

        return IndividualSimulationResponse(
            run_id=run_id,
            visit_id=visit_id,
            customer_id=final_state.get("customer_id"),
            completed=completed,
            visited_nodes=final_state.get("visited_nodes", []),
            decision=decision,
            human_handoff=final_state.get("human_handoff", False),
            handoff_category=final_state.get("handoff_category"),
            handoff_reason=final_state.get("handoff_reason"),
            errors=errors,
            scheduling_applied=False,
            success=(completed and decision is not None and not errors),
        )
