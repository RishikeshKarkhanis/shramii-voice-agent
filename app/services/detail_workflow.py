from langsmith import traceable

from app.services.conversation_service import ConversationService

from app.services.rag_service import get_rag_service

from app.schemas.details import DetailConversationState

from app.schemas.rag import RAGInput, RAGResult


class DetailWorkflow:

    MAX_FAQ_REQUESTS = 3

    def __init__(self, conversation_service=None, rag_service=None):

        self.conversation_service = (
            conversation_service
            if conversation_service is not None
            else ConversationService()
        )

        self.rag_service = rag_service

    # ======================================
    # RESOLVE FAQ
    # ======================================

    @traceable(
        name="detail_workflow.resolve_faq",
        run_type="chain",
        tags=["detail-agent", "rag"],
    )
    def resolve_faq(self, state: DetailConversationState) -> RAGResult:

        question = state.details.faq_question

        if not question or not question.strip():

            raise ValueError("No FAQ question available")

        request = RAGInput(
            run_id=state.run_id,
            visit_id=state.visit_id,
            customer_id=state.customer_id,
            question=question,
            language=state.details.language.value,
        )

        if self.rag_service is None:

            self.rag_service = get_rag_service()

        return self.rag_service.answer(request)

    # ======================================
    # RUN COMPLETE DETAIL WORKFLOW
    # ======================================

    @traceable(
        name="detail_workflow.run",
        run_type="chain",
        tags=["detail-agent", "rag", "workflow"],
    )
    def run(
        self, state: DetailConversationState, responses: list[str]
    ) -> tuple[DetailConversationState, list[RAGResult]]:

        rag_results = []

        response_index = 0

        while not state.completed:

            # Resolve pending FAQ before consuming
            # another customer response.

            if state.paused_for_rag:

                if len(rag_results) >= self.MAX_FAQ_REQUESTS:

                    state = self.conversation_service.escalate(
                        state, "Maximum FAQ requests exceeded"
                    )

                    break

                rag_result = self.resolve_faq(state)

                rag_results.append(rag_result)

                state = self.conversation_service.resume_after_rag(
                    state=state,
                    answer=rag_result.answer,
                    answer_found=rag_result.answer_found,
                )

                if rag_result.error and state.final_result is not None:

                    state.final_result.reason = "RAG pipeline execution failed"

                    state.final_result.handoff_reason = rag_result.reason

                continue

            # No remaining customer responses.

            if response_index >= len(responses):

                state = self.conversation_service.escalate(
                    state,
                    "Customer responses exhausted "
                    "before required details were collected",
                )

                break

            # Process next customer response.

            response = responses[response_index]

            response_index += 1

            state = self.conversation_service.process_turn(state, response)

        return state, rag_results
