import json
import logging

from langsmith import traceable

from app.services.llm_service import get_llm
from app.agents.calling_agent import CallingAgent
from app.agents.detail_agent import DetailAgent

from app.schemas.alternative import (
    AlternativeInput,
    AlternativeIntent,
    AlternativeSelection,
    AlternativeResult,
)

from app.prompts.alternative_prompt import ALTERNATIVE_PROMPT

logger = logging.getLogger(__name__)


class AlternativeService:

    def __init__(self, llm=None):
        self.calling_agent = CallingAgent()

        self.llm = llm if llm is not None else get_llm()

        self.structured_llm = self.llm.with_structured_output(AlternativeSelection)

        self.chain = ALTERNATIVE_PROMPT | self.structured_llm

    # ======================================
    # FORMAT OFFERED SLOTS
    # ======================================

    @staticmethod
    def format_alternatives(alternatives):
        options = []

        for index, slot in enumerate(alternatives, start=1):
            options.append(
                {
                    "option_number": index,
                    "slot_id": slot.slot_id,
                    "time": slot.start_time.strftime("%I:%M %p"),
                    "date": slot.slot_date.isoformat(),
                }
            )

        return json.dumps(options, indent=2)

    # ======================================
    # INTERPRET CUSTOMER RESPONSE
    # ======================================

    @traceable(
        name="alternative_service.interpret",
        run_type="chain",
        tags=["alternative-slot", "scheduling"],
    )
    def interpret(self, request: AlternativeInput) -> AlternativeResult:

        response = request.response.strip()
        normalized = response.casefold()

        # Deterministic safety detection.

        if any(phrase in normalized for phrase in DetailAgent.SAFETY_PHRASES):
            return AlternativeResult(
                intent=AlternativeIntent.URGENT,
                reason="Customer reported a safety hazard",
            )

        # Deterministic opt-out detection.

        if self.calling_agent.is_opt_out(response):
            return AlternativeResult(
                intent=AlternativeIntent.OPT_OUT,
                reason="Customer requested no further calls",
            )

        if not response:
            return AlternativeResult(
                intent=AlternativeIntent.AMBIGUOUS, reason="Customer response is empty"
            )

        try:
            selection = self.chain.invoke(
                {
                    "alternatives": self.format_alternatives(request.alternatives),
                    "response": response,
                }
            )

            if selection is None:
                raise ValueError("Empty structured response")

            if not isinstance(selection, AlternativeSelection):
                selection = AlternativeSelection.model_validate(selection)

            return self.validate_selection(request, selection)

        except Exception as exc:
            logger.exception("Alternative interpretation failed")

            return AlternativeResult(
                intent=AlternativeIntent.AMBIGUOUS,
                reason="Unable to interpret customer response",
                error=type(exc).__name__,
            )

    # ======================================
    # VALIDATE SELECTED SLOT
    # ======================================

    @staticmethod
    def validate_selection(
        request: AlternativeInput, selection: AlternativeSelection
    ) -> AlternativeResult:

        if selection.intent != AlternativeIntent.ACCEPT:
            return AlternativeResult(intent=selection.intent, reason=selection.reason)

        offered_slots = {slot.slot_id: slot for slot in request.alternatives}

        selected_slot = offered_slots.get(selection.selected_slot_id)

        if selected_slot is None:
            return AlternativeResult(
                intent=AlternativeIntent.AMBIGUOUS,
                reason="Selected slot was not offered",
            )

        return AlternativeResult(
            intent=AlternativeIntent.ACCEPT,
            selected_slot=selected_slot,
            reason=selection.reason,
        )
