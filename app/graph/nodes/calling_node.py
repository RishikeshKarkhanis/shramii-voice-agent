import logging

from langsmith import traceable

from app.graph.state import CustomerGraphState

from app.services.calling_service import CallingService

from app.schemas.call import CallExecutionInput, CallAction, CallIntent

from app.schemas.handoff import HandoffCategory

logger = logging.getLogger(__name__)


class CallingNode:

    def __init__(self, calling_service=None):

        self.calling_service = calling_service or CallingService()

    @traceable(
        name="graph.calling_node", run_type="chain", tags=["langgraph", "calling-agent"]
    )
    def __call__(self, state: CustomerGraphState) -> dict:

        visited_nodes = [*state["visited_nodes"], "calling"]

        errors = list(state["errors"])

        try:

            request = CallExecutionInput(
                run_id=state["run_id"],
                visit_id=state["visit_id"],
                responses=state["call_responses"],
            )

            execution = self.calling_service.execute(request)

            result = execution.final_result

            if execution.logging_error:
                errors.append(execution.logging_error)

            updates = {
                "customer_id": execution.customer_id,
                "call_result": execution,
                "visited_nodes": visited_nodes,
                "errors": errors,
            }

            # ======================================
            # HUMAN HANDOFF
            # ======================================

            if result.human_handoff or result.next_action == CallAction.HUMAN_HANDOFF:

                updates.update(
                    {
                        "human_handoff": True,
                        "handoff_category": (HandoffCategory.INVALID_RESPONSE),
                        "handoff_reason": result.reason,
                        "next_node": "handoff",
                    }
                )

                return updates

            # ======================================
            # CONFIRMATION OR RESCHEDULING
            # ======================================

            if result.next_action == CallAction.DETAIL_AGENT:

                updates["next_node"] = "detail"

                return updates

            # ======================================
            # CANCELLATION, NO ANSWER, OPT-OUT
            # ======================================

            if (
                result.next_action == CallAction.DECISION_AGENT
                or result.intent == CallIntent.OPT_OUT
                or result.do_not_call
            ):

                updates["next_node"] = "decision"

                return updates

            # ======================================
            # END WORKFLOW
            # ======================================

            if result.next_action == CallAction.END:

                updates.update({"next_node": "end", "completed": True})

                return updates

            # ======================================
            # UNEXPECTED ROUTING STATE
            # ======================================

            updates.update(
                {
                    "human_handoff": True,
                    "handoff_category": (HandoffCategory.SYSTEM_FAILURE),
                    "handoff_reason": ("Calling Agent returned an unexpected action"),
                    "next_node": "handoff",
                }
            )

            return updates

        except Exception as exc:

            logger.exception("Calling node execution failed")

            errors.append(f"Calling node failed: {type(exc).__name__}")

            return {
                "visited_nodes": visited_nodes,
                "errors": errors,
                "human_handoff": True,
                "handoff_category": (HandoffCategory.SYSTEM_FAILURE),
                "handoff_reason": ("Calling Agent execution failed"),
                "next_node": "handoff",
            }
