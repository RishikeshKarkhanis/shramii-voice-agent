import logging

from langsmith import traceable

from app.graph.state import CustomerGraphState

from app.database.postgres import SessionLocal
from app.repositories.visit_repository import VisitRepository

from app.schemas.call import CallIntent
from app.schemas.details import DetailIntent

from app.schemas.decision import DecisionInput, DecisionIntent

from app.schemas.handoff import HandoffCategory

logger = logging.getLogger(__name__)


class DecisionNode:

    CALL_INTENT_MAP = {
        CallIntent.CONFIRM: DecisionIntent.CONFIRM,
        CallIntent.CANCEL: DecisionIntent.CANCEL,
        CallIntent.RESCHEDULE: DecisionIntent.RESCHEDULE,
        CallIntent.NO_ANSWER: DecisionIntent.NO_ANSWER,
        CallIntent.OPT_OUT: DecisionIntent.OPT_OUT,
    }

    DETAIL_INTENT_MAP = {
        DetailIntent.CONFIRM: DecisionIntent.CONFIRM,
        DetailIntent.CANCEL: DecisionIntent.CANCEL,
        DetailIntent.RESCHEDULE: DecisionIntent.RESCHEDULE,
        DetailIntent.OPT_OUT: DecisionIntent.OPT_OUT,
    }

    # ======================================
    # LOAD BOOKING CONTEXT
    # ======================================

    @staticmethod
    def get_booking_context(visit_id: int) -> dict:

        with SessionLocal() as session:

            repository = VisitRepository(session)

            visit = repository.get_by_id(visit_id)

            if visit is None:

                raise ValueError(f"Visit {visit_id} not found")

            return {
                "customer_id": visit.customer_id,
                "appliance": visit.appliance,
                "problem": visit.problem,
                "landmark": visit.customer.landmark,
                "do_not_call": visit.customer.do_not_call,
            }

    # ======================================
    # RESOLVE FINAL CUSTOMER INTENT
    # ======================================

    def resolve_intent(self, state: CustomerGraphState) -> DecisionIntent:

        detail_execution = state["detail_result"]

        call_execution = state["call_result"]

        if detail_execution is not None:

            result = detail_execution.final_result

            if result.details.urgent:
                return DecisionIntent.HUMAN_HANDOFF

            if result.do_not_call:
                return DecisionIntent.OPT_OUT

        if state["human_handoff"]:
            return DecisionIntent.HUMAN_HANDOFF

        # Latest explicit detail intent takes priority.

        if detail_execution is not None:

            detail_intent = detail_execution.final_result.details.intent

            if detail_intent in self.DETAIL_INTENT_MAP:

                return self.DETAIL_INTENT_MAP[detail_intent]

        # Fall back to the original calling intent.

        if call_execution is not None:

            call_result = call_execution.final_result

            if call_result.do_not_call:
                return DecisionIntent.OPT_OUT

            return self.CALL_INTENT_MAP.get(call_result.intent, DecisionIntent.UNKNOWN)

        return DecisionIntent.UNKNOWN

    # ======================================
    # BUILD STRUCTURED DECISION INPUT
    # ======================================

    def build_decision(self, state: CustomerGraphState, context: dict) -> DecisionInput:

        intent = self.resolve_intent(state)

        problem = context["problem"]

        landmark = context["landmark"]

        preferred_time = None

        urgent = False

        urgency_reason = None

        do_not_call = context["do_not_call"]

        human_handoff = state["human_handoff"]

        handoff_category = state["handoff_category"]

        handoff_reason = state["handoff_reason"]

        # Use extracted details whenever available.

        if state["detail_result"] is not None:

            result = state["detail_result"].final_result

            details = result.details

            problem = details.problem or problem

            landmark = details.landmark or landmark

            preferred_time = details.preferred_time

            urgent = details.urgent

            urgency_reason = details.urgency_reason

            do_not_call = (
                do_not_call
                or result.do_not_call
                or details.intent == DetailIntent.OPT_OUT
            )

        if state["call_result"] is not None:

            do_not_call = do_not_call or state["call_result"].final_result.do_not_call

        # Safety has the highest priority.

        if urgent:

            intent = DecisionIntent.HUMAN_HANDOFF

            human_handoff = True

            handoff_category = HandoffCategory.URGENT_SAFETY

            handoff_reason = (
                urgency_reason or handoff_reason or "Customer reported a safety hazard"
            )

        elif do_not_call:

            intent = DecisionIntent.OPT_OUT

        # Unknown intent must never modify a booking.

        elif intent == DecisionIntent.UNKNOWN:

            intent = DecisionIntent.HUMAN_HANDOFF

            human_handoff = True

            handoff_category = HandoffCategory.AMBIGUOUS_RESPONSE

            handoff_reason = "Unable to determine final customer intent"

        return DecisionInput(
            run_id=state["run_id"],
            visit_id=state["visit_id"],
            customer_id=context["customer_id"],
            intent=intent,
            appliance=context["appliance"],
            problem=problem,
            landmark=landmark,
            preferred_time=preferred_time,
            urgent=urgent,
            urgency_reason=urgency_reason,
            do_not_call=do_not_call,
            human_handoff=human_handoff,
            handoff_category=handoff_category,
            handoff_reason=handoff_reason,
            alternative_responses=list(state["alternative_responses"]),
        )

    # ======================================
    # MAIN NODE EXECUTION
    # ======================================

    @traceable(
        name="graph.decision_node",
        run_type="chain",
        tags=["langgraph", "decision-agent"],
    )
    def __call__(self, state: CustomerGraphState) -> dict:

        updates = {
            "visited_nodes": [*state["visited_nodes"], "decision"],
            "errors": list(state["errors"]),
        }

        try:

            context = self.get_booking_context(state["visit_id"])

            decision = self.build_decision(state, context)

            updates.update(
                {
                    "customer_id": decision.customer_id,
                    "decision_input": decision,
                    "human_handoff": decision.human_handoff,
                    "handoff_category": decision.handoff_category,
                    "handoff_reason": decision.handoff_reason,
                    "next_node": "end",
                    "completed": True,
                }
            )

            return updates

        except Exception as exc:

            logger.exception("Decision preparation failed")

            updates["errors"].append(
                f"Decision preparation failed: " f"{type(exc).__name__}"
            )

            updates.update(
                {
                    "decision_input": None,
                    "human_handoff": True,
                    "handoff_category": (HandoffCategory.SYSTEM_FAILURE),
                    "handoff_reason": ("Unable to prepare scheduling decision"),
                    "next_node": "end",
                    "completed": True,
                }
            )

            return updates
