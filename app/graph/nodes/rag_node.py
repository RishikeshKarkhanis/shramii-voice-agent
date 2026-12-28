import logging

from langsmith import traceable

from app.graph.state import CustomerGraphState

from app.services.conversation_service import ConversationService
from app.services.detail_workflow import DetailWorkflow

from app.schemas.handoff import HandoffCategory

logger = logging.getLogger(__name__)


class RAGNode:

    MAX_FAQ_REQUESTS = 3

    def __init__(self, conversation_service=None, detail_workflow=None):

        self.conversation_service = conversation_service or ConversationService()

        self.detail_workflow = detail_workflow or DetailWorkflow(
            conversation_service=self.conversation_service
        )

    # ======================================
    # MAIN NODE EXECUTION
    # ======================================

    @traceable(name="graph.rag_node", run_type="chain", tags=["langgraph", "rag"])
    def __call__(self, state: CustomerGraphState) -> dict:

        updates = {
            "visited_nodes": [*state["visited_nodes"], "rag"],
            "errors": list(state["errors"]),
            "rag_results": list(state["rag_results"]),
        }

        conversation = None

        try:

            # ======================================
            # VALIDATE CONVERSATION STATE
            # ======================================

            if state["detail_state"] is None:

                raise ValueError("RAG node requires an active conversation")

            conversation = state["detail_state"].model_copy(deep=True)

            if conversation.completed:

                updates.update({"detail_state": conversation, "next_node": "detail"})

                return updates

            if not conversation.paused_for_rag:

                raise ValueError("Conversation is not waiting for a FAQ answer")

            # ======================================
            # PREVENT UNLIMITED FAQ LOOPS
            # ======================================

            if state["faq_requests"] >= self.MAX_FAQ_REQUESTS:

                self.conversation_service.escalate(
                    conversation, "Maximum FAQ requests exceeded"
                )

                updates.update({"detail_state": conversation, "next_node": "detail"})

                return updates

            # ======================================
            # EXECUTE RAG PIPELINE
            # ======================================

            updates["faq_requests"] = state["faq_requests"] + 1

            rag_result = self.detail_workflow.resolve_faq(conversation)

            updates["rag_results"].append(rag_result)

            # ======================================
            # RESUME CONVERSATION
            # ======================================

            self.conversation_service.resume_after_rag(
                conversation,
                answer=rag_result.answer,
                answer_found=(
                    rag_result.answer_found
                    and not rag_result.human_handoff
                    and not rag_result.error
                ),
            )

            # ======================================
            # HANDLE RAG PIPELINE FAILURE
            # ======================================

            if rag_result.error:

                updates["errors"].append(f"RAG pipeline failed: {rag_result.error}")

                if conversation.final_result is not None:

                    conversation.final_result.reason = "RAG pipeline execution failed"

                    conversation.final_result.handoff_reason = rag_result.reason

            # Return to Detail Node for either
            # conversation continuation or persistence.

            updates.update({"detail_state": conversation, "next_node": "detail"})

            return updates

        except Exception as exc:

            logger.exception("RAG node execution failed")

            updates["errors"].append(f"RAG node failed: {type(exc).__name__}")

            # Preserve and persist the conversation
            # whenever possible.

            if conversation is not None:

                try:

                    self.conversation_service.escalate(
                        conversation, "RAG node execution failed"
                    )

                    if conversation.final_result is not None:

                        conversation.final_result.reason = "RAG node execution failed"

                    updates.update(
                        {"detail_state": conversation, "next_node": "detail"}
                    )

                    return updates

                except Exception:

                    logger.exception("Conversation escalation failed")

            updates.update(
                {
                    "human_handoff": True,
                    "handoff_category": (HandoffCategory.SYSTEM_FAILURE),
                    "handoff_reason": ("RAG node execution failed"),
                    "next_node": "handoff",
                }
            )

            return updates
