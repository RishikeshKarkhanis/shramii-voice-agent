import logging

from langsmith import traceable

from app.config import get_settings

from app.database.postgres import SessionLocal

from app.repositories.customer_repository import CustomerRepository

from app.repositories.visit_repository import VisitRepository

from app.repositories.log_repository import LogRepository

from app.services.conversation_service import ConversationService

from app.schemas.details import (
    DetailExecutionInput,
    DetailExecutionResult,
    DetailConversationState,
    DetailAction,
)

from app.services.detail_workflow import (
    DetailWorkflow
)

from app.schemas.rag import RAGResult

from app.schemas.documents import CallTranscript, TranscriptMessage, ExtractedDetails

logger = logging.getLogger(__name__)

settings = get_settings()


class DetailService:

    def __init__(self,conversation_service=None,rag_service=None):
        self.conversation_service = (
            conversation_service
            if conversation_service is not None
            else ConversationService()
        )

        self.detail_workflow = DetailWorkflow(
            conversation_service=self.conversation_service,
            rag_service=rag_service
        )

        self.log_repository = LogRepository()

    # ======================================
    # FETCH BOOKING CONTEXT
    # ======================================

    @traceable(
        name="detail_service.get_booking_context",
        run_type="tool",
        tags=["postgresql", "database"],
    )
    def get_booking_context(self, visit_id: int) -> dict:

        with SessionLocal() as session:

            visit_repo = VisitRepository(session)

            visit = visit_repo.get_by_id(visit_id)

            if visit is None:
                raise ValueError(f"Visit {visit_id} not found")

            if visit.customer.do_not_call:
                raise ValueError("Customer has opted out of calls")

            if visit.status == "cancelled":
                raise ValueError("Visit is already cancelled")

            allocation = visit_repo.get_active_allocation(visit_id)

            if allocation is None:
                raise ValueError("Visit has no active allocation")

            return {
                "visit_id": visit.id,
                "customer_id": visit.customer_id,
                "customer_name": visit.customer.name,
                "appliance": visit.appliance,
                "original_time": (allocation.slot.start_time),
            }

    # ======================================
    # SAVE CONVERSATION TRANSCRIPT
    # ======================================

    @traceable(
        name="detail_service.save_transcript",
        run_type="tool",
        tags=["mongodb", "transcript"],
    )
    def save_transcript(self, state: DetailConversationState) -> str:

        call_status = "completed"

        if state.final_result.do_not_call:
            call_status = "opted_out"

        elif state.final_result.reason == "LLM extraction failed":
            call_status = "failed"

        transcript = CallTranscript(
            run_id=state.run_id,
            visit_id=state.visit_id,
            customer_id=state.customer_id,
            agent="detail_agent",
            language=state.details.language.value,
            call_status=call_status,
            messages=[
                TranscriptMessage(role=message.role, content=message.content)
                for message in state.conversation
            ],
        )

        return self.log_repository.save_transcript(transcript)

    # ======================================
    # SAVE EXTRACTED JSON
    # ======================================

    @traceable(
        name="detail_service.save_extracted_details",
        run_type="tool",
        tags=["mongodb", "extraction"],
    )
    def save_extracted_details(self, state: DetailConversationState) -> str:

        raw_input = "\n".join(
            message.content
            for message in state.conversation
            if message.role == "customer"
        )

        document = ExtractedDetails(
            run_id=state.run_id,
            visit_id=state.visit_id,
            customer_id=state.customer_id,
            model=settings.llm_model,
            raw_input=raw_input,
            extracted_json=(state.details.model_dump(mode="json")),
            urgent=state.details.urgent,
            needs_clarification=(
                bool(state.final_result.missing_fields)
                or state.details.ambiguous_time
                or state.final_result.next_action == DetailAction.CLARIFY
            ),
        )

        return self.log_repository.save_extracted_details(document)

    # ======================================
    # PERSIST CUSTOMER OPT-OUT
    # ======================================

    @traceable(
        name="detail_service.persist_opt_out",
        run_type="tool",
        tags=["postgresql", "opt-out"],
    )
    def persist_opt_out(self, customer_id: int):

        with SessionLocal() as session:

            with session.begin():

                customer_repo = CustomerRepository(session)

                customer_repo.set_do_not_call(customer_id, True)

    # ======================================
    # PERSIST CONVERSATION RESULT
    # ======================================

    def persist_result(
        self, state: DetailConversationState, remaining_responses=None
    ) -> DetailExecutionResult:

        if state.final_result is None:
            raise ValueError("Conversation has no result")

        transcript_id = None
        extracted_details_id = None

        logging_errors = []

        # Persist opt-out before optional logging.
        if state.final_result.do_not_call:

            self.persist_opt_out(state.customer_id)

        # Save transcript independently.
        try:

            transcript_id = self.save_transcript(state)

        except Exception:

            logger.exception("Detail transcript persistence failed")

            logging_errors.append("Transcript persistence failed")

        # Save extracted JSON independently.
        try:

            extracted_details_id = self.save_extracted_details(state)

        except Exception:

            logger.exception("Extracted details persistence failed")

            logging_errors.append("Extracted details persistence failed")

        return DetailExecutionResult(
            run_id=state.run_id,
            visit_id=state.visit_id,
            customer_id=state.customer_id,
            turns=state.turns,
            final_result=state.final_result,
            conversation=state.conversation,
            transcript_id=transcript_id,
            extracted_details_id=extracted_details_id,
            logging_error=("; ".join(logging_errors) if logging_errors else None),
            state=state,
            remaining_responses=(remaining_responses or []),
        )

    # ======================================
    # MAIN EXECUTION
    # ======================================

    @traceable(
    name="detail_service.execute",
    run_type="chain",
    tags=["detail-service", "simulation"]
    )
    def execute(self, request: DetailExecutionInput) -> DetailExecutionResult:

        context = self.get_booking_context(
            request.visit_id
        )

        state = self.conversation_service.start(
            run_id=request.run_id,

            visit_id=context["visit_id"],

            customer_id=context["customer_id"],

            appliance=context["appliance"],

            original_time=context["original_time"],

            initial_intent=request.initial_intent
        )

        state, rag_results = self.detail_workflow.run(
            state,
            request.responses
        )

        result = self.persist_result(state)

        result.rag_results = rag_results

        return result
