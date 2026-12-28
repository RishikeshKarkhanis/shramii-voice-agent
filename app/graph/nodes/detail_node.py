import logging

from langsmith import traceable

from app.graph.state import CustomerGraphState

from app.services.conversation_service import ConversationService
from app.services.detail_service import DetailService

from app.schemas.call import CallIntent

from app.schemas.details import DetailIntent, DetailAction

from app.schemas.handoff import HandoffCategory

logger = logging.getLogger(__name__)


class DetailNode:

    def __init__(self, conversation_service=None, detail_service=None):

        self.conversation_service = conversation_service or ConversationService()

        self.detail_service = detail_service or DetailService(
            conversation_service=self.conversation_service
        )

    # ======================================
    # INITIALIZE CONVERSATION
    # ======================================

    def initialize_conversation(self, state: CustomerGraphState):

        context = self.detail_service.get_booking_context(state["visit_id"])

        call_result = state["call_result"]

        if (
            call_result is not None
            and call_result.final_result.intent == CallIntent.RESCHEDULE
        ):
            initial_intent = DetailIntent.RESCHEDULE

        else:
            initial_intent = DetailIntent.CONFIRM

        return self.conversation_service.start(
            run_id=state["run_id"],
            visit_id=state["visit_id"],
            customer_id=context["customer_id"],
            appliance=context["appliance"],
            original_time=context["original_time"],
            initial_intent=initial_intent,
        )

    # ======================================
    # IDENTIFY HANDOFF CATEGORY
    # ======================================

    @staticmethod
    def get_handoff_category(detail_result, rag_results):
        if detail_result.details.urgent:
            return HandoffCategory.URGENT_SAFETY

        if "failed" in detail_result.reason.lower():
            return HandoffCategory.SYSTEM_FAILURE

        if rag_results:

            latest_rag = rag_results[-1]

            if latest_rag.error:
                return HandoffCategory.SYSTEM_FAILURE

            if not latest_rag.answer_found:
                return HandoffCategory.UNKNOWN_FAQ

        return HandoffCategory.AMBIGUOUS_RESPONSE

    # ======================================
    # PERSIST TERMINAL CONVERSATION
    # ======================================

    def finalize_conversation(self, state, conversation, response_index, updates):

        remaining_responses = state["detail_responses"][response_index:]

        execution = self.detail_service.persist_result(
            conversation, remaining_responses=remaining_responses
        )

        execution.rag_results = list(state["rag_results"])

        result = execution.final_result

        updates["detail_result"] = execution

        if execution.logging_error:
            updates["errors"].append(execution.logging_error)

        if result.human_handoff or result.next_action == DetailAction.HUMAN_HANDOFF:

            updates.update(
                {
                    "human_handoff": True,
                    "handoff_category": self.get_handoff_category(
                        result, state["rag_results"]
                    ),
                    "handoff_reason": (result.handoff_reason or result.reason),
                    "next_node": "handoff",
                }
            )

        else:
            updates["next_node"] = "decision"

        return updates

    # ======================================
    # MAIN NODE EXECUTION
    # ======================================

    @traceable(
        name="graph.detail_node", run_type="chain", tags=["langgraph", "detail-agent"]
    )
    def __call__(self, state: CustomerGraphState) -> dict:

        updates = {
            "visited_nodes": [*state["visited_nodes"], "detail"],
            "errors": list(state["errors"]),
        }

        try:

            # Initialize or restore conversation.

            if state["detail_state"] is None:

                conversation = self.initialize_conversation(state)

            else:

                conversation = state["detail_state"].model_copy(deep=True)

            response_index = state["detail_response_index"]

            updates["customer_id"] = conversation.customer_id

            # Process one response per iteration.

            if not conversation.completed and not conversation.paused_for_rag:

                responses = state["detail_responses"]

                if response_index >= len(responses):

                    self.conversation_service.escalate(
                        conversation,
                        "Customer responses exhausted before "
                        "required details could be collected",
                    )

                else:

                    response = responses[response_index]

                    response_index += 1

                    self.conversation_service.process_turn(conversation, response)

            updates.update(
                {"detail_state": conversation, "detail_response_index": response_index}
            )

            # ======================================
            # TERMINAL CONVERSATION
            # ======================================

            if conversation.completed:

                return self.finalize_conversation(
                    state, conversation, response_index, updates
                )

            # ======================================
            # RAG REQUEST
            # ======================================

            if conversation.paused_for_rag:

                updates["next_node"] = "rag"

                return updates

            # ======================================
            # CONTINUE CONVERSATION
            # ======================================

            updates["next_node"] = "detail"

            return updates

        except Exception as exc:

            logger.exception("Detail node execution failed")

            updates["errors"].append(f"Detail node failed: {type(exc).__name__}")

            updates.update(
                {
                    "human_handoff": True,
                    "handoff_category": (HandoffCategory.SYSTEM_FAILURE),
                    "handoff_reason": ("Detail Agent execution failed"),
                    "next_node": "handoff",
                }
            )

            return updates
