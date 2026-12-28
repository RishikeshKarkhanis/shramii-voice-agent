from langsmith import traceable

from app.graph.state import CustomerGraphState

from app.schemas.handoff import HandoffCategory


class HandoffNode:

    @traceable(
        name="graph.handoff_node", run_type="chain", tags=["langgraph", "human-handoff"]
    )
    def __call__(self, state: CustomerGraphState) -> dict:

        category = state["handoff_category"] or HandoffCategory.AMBIGUOUS_RESPONSE

        reason = (
            state["handoff_reason"] or "Customer interaction requires human assistance"
        )

        detail_execution = state["detail_result"]

        # Safety escalation overrides other categories.

        if detail_execution is not None:

            details = detail_execution.final_result.details

            if details.urgent:

                category = HandoffCategory.URGENT_SAFETY

                reason = details.urgency_reason or reason

        return {
            "human_handoff": True,
            "handoff_category": category,
            "handoff_reason": reason,
            "visited_nodes": [*state["visited_nodes"], "handoff"],
            "next_node": "decision",
        }
