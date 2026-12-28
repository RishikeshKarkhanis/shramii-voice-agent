from langsmith import traceable

from app.agents.detail_agent import DetailAgent

from app.schemas.details import (
    DetailInput,
    DetailResult,
    DetailMessage,
    DetailAction,
    DetailIntent,
    DetailConversationState,
)

from app.prompts.detail_prompt import (
    INITIAL_DETAIL_MESSAGE,
    CLARIFICATION_HANDOFF_MESSAGE,
)


class ConversationService:

    MAX_TURNS = 8

    def __init__(self, agent=None):

        self.agent = agent if agent is not None else DetailAgent()

    # ======================================
    # INITIALIZE CONVERSATION
    # ======================================

    def start(
        self,
        run_id,
        visit_id,
        customer_id,
        appliance,
        original_time=None,
        initial_intent=DetailIntent.CONTINUE,
    ) -> DetailConversationState:

        state = DetailConversationState(
            run_id=run_id,
            visit_id=visit_id,
            customer_id=customer_id,
            appliance=appliance,
            original_time=original_time,
        )

        state.details.appliance = appliance
        state.details.intent = initial_intent

        state.conversation.append(
            DetailMessage(role="agent", content=INITIAL_DETAIL_MESSAGE)
        )

        return state

    # ======================================
    # UPDATE CONVERSATION STATE
    # ======================================

    def apply_result(
        self, state: DetailConversationState, result: DetailResult
    ) -> DetailConversationState:

        state.details = result.details.model_copy(deep=True)

        state.clarification_attempts = result.clarification_attempts

        state.turns.append(result)

        state.final_result = result

        state.conversation.append(DetailMessage(role="agent", content=result.message))

        state.paused_for_rag = result.next_action == DetailAction.RAG

        state.completed = result.next_action in (
            DetailAction.DECISION_AGENT,
            DetailAction.HUMAN_HANDOFF,
        )

        return state

    # ======================================
    # FORCE HUMAN HANDOFF
    # ======================================

    def escalate(
        self, state: DetailConversationState, reason: str
    ) -> DetailConversationState:

        result = DetailResult(
            run_id=state.run_id,
            visit_id=state.visit_id,
            customer_id=state.customer_id,
            details=state.details.model_copy(deep=True),
            missing_fields=(self.agent.get_missing_fields(state.details)),
            next_action=DetailAction.HUMAN_HANDOFF,
            message=CLARIFICATION_HANDOFF_MESSAGE,
            reason=reason,
            clarification_attempts=(state.clarification_attempts),
            human_handoff=True,
            handoff_reason=reason,
        )

        return self.apply_result(state, result)

    # ======================================
    # PROCESS ONE CUSTOMER RESPONSE
    # ======================================

    @traceable(
        name="conversation_service.process_turn",
        run_type="chain",
        tags=["conversation", "detail-agent"],
    )
    def process_turn(
        self, state: DetailConversationState, response: str
    ) -> DetailConversationState:

        if state.completed:

            raise ValueError("Conversation already completed")

        if state.paused_for_rag:

            raise ValueError("Resolve FAQ before continuing")

        if state.turn_count >= self.MAX_TURNS:

            return self.escalate(state, "Maximum conversation turns exhausted")

        state.conversation.append(DetailMessage(role="customer", content=response))

        state.turn_count += 1

        request = DetailInput(
            run_id=state.run_id,
            visit_id=state.visit_id,
            customer_id=state.customer_id,
            appliance=state.appliance,
            original_time=state.original_time,
            conversation=state.conversation,
            previous_details=state.details,
            clarification_attempts=(state.clarification_attempts),
        )

        result = self.agent.process(request)

        return self.apply_result(state, result)

    # ======================================
    # RESUME AFTER RAG
    # ======================================

    def resume_after_rag(
        self, state: DetailConversationState, answer: str, answer_found: bool
    ) -> DetailConversationState:

        if not state.paused_for_rag:

            raise ValueError("Conversation is not waiting for RAG")

        state.paused_for_rag = False

        state.conversation.append(DetailMessage(role="agent", content=answer))

        if not answer_found:

            return self.escalate(state, "FAQ answer unavailable in knowledge base")

        state.details.faq_question = None

        request = DetailInput(
            run_id=state.run_id,
            visit_id=state.visit_id,
            customer_id=state.customer_id,
            appliance=state.appliance,
            original_time=state.original_time,
            conversation=state.conversation,
            previous_details=state.details,
            clarification_attempts=(state.clarification_attempts),
        )

        # No additional LLM call is required.
        result = self.agent.evaluate(request, state.details.model_copy(deep=True))

        return self.apply_result(state, result)

    # ======================================
    # RUN SIMULATED CONVERSATION
    # ======================================

    @traceable(
        name="conversation_service.run",
        run_type="chain",
        tags=["conversation", "simulation"],
    )
    def run(
        self, state: DetailConversationState, responses: list[str]
    ) -> DetailConversationState:

        for response in responses:

            if state.completed or state.paused_for_rag:
                break

            state = self.process_turn(state, response)

        if not state.completed and not state.paused_for_rag:

            state = self.escalate(
                state,
                "Customer responses exhausted before "
                "required details were collected",
            )

        return state
