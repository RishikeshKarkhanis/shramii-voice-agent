import logging
import json
import re

from langsmith import traceable

from app.services.llm_service import get_llm

from app.schemas.details import (
    DetailInput,
    DetailResult,
    DetailIntent,
    DetailAction,
    DetailField,
    ExtractedRepairDetails,
)

from app.prompts.detail_prompt import (
    DETAIL_PROMPT,
    FIELD_QUESTIONS,
    AMBIGUOUS_TIME_MESSAGE,
    UNAVAILABLE_MESSAGE,
    UNKNOWN_INTENT_MESSAGE,
    DETAILS_COMPLETE_MESSAGE,
    CANCELLATION_MESSAGE,
    OPT_OUT_MESSAGE,
    URGENT_SAFETY_MESSAGE,
    CLARIFICATION_HANDOFF_MESSAGE,
    SYSTEM_FAILURE_MESSAGE,
)

logger = logging.getLogger(__name__)


class DetailAgent:

    MAX_CLARIFICATIONS = 2

    SAFETY_PHRASES = (
        "burning smell",
        "smell of burning",
        "electrical sparks",
        "electric shock",
        "gas leak",
        "jalne ki smell",
        "jalne ki badbu",
        "जलने की बदबू",
        "जलने की गंध",
        "करंट लग",
    )

    def __init__(self, llm=None):

        self.llm = llm if llm is not None else get_llm()

        self.structured_llm = self.llm.with_structured_output(ExtractedRepairDetails)

        self.chain = DETAIL_PROMPT | self.structured_llm

    # ======================================
    # PREPARE CONVERSATION CONTEXT
    # ======================================

    @staticmethod
    def prepare_context(request: DetailInput) -> dict:

        conversation = json.dumps(
            [message.model_dump() for message in request.conversation],
            ensure_ascii=False,
        )

        original_time = (
            request.original_time.strftime("%H:%M")
            if request.original_time
            else "Unknown"
        )

        return {
            "appliance": request.appliance,
            "original_time": original_time,
            "previous_details": (request.previous_details.model_dump_json()),
            "conversation": conversation,
        }

    # ======================================
    # DETERMINISTIC SAFETY CHECK
    # ======================================

    def detect_safety_signal(self, request: DetailInput) -> str | None:

        customer_messages = [
            message.content.casefold()
            for message in request.conversation
            if message.role == "customer"
        ]

        text = " ".join(customer_messages)

        text = re.sub(r"\s+", " ", text)

        for phrase in self.SAFETY_PHRASES:

            if phrase in text:

                return f"Potential safety hazard detected: " f"{phrase}"

        return None

    # ======================================
    # STRUCTURED LLM EXTRACTION
    # ======================================

    @traceable(
        name="detail_agent.extract",
        run_type="chain",
        tags=["detail-agent", "extraction"],
    )
    def extract(self, request: DetailInput) -> ExtractedRepairDetails:

        context = self.prepare_context(request)

        details = self.chain.invoke(context)

        if details is None:

            raise ValueError("LLM returned empty structured output")

        if not isinstance(details, ExtractedRepairDetails):

            details = ExtractedRepairDetails.model_validate(details)

        # Use the booked appliance as a fallback.

        if not details.appliance:

            details.appliance = request.appliance

        # Never retain an exact time when the
        # latest preference is ambiguous.

        if details.ambiguous_time:

            details.preferred_time = None

        # Preserve previously reported urgency.

        if request.previous_details.urgent:

            details.urgent = True

            details.urgency_reason = (
                details.urgency_reason or request.previous_details.urgency_reason
            )

        # Normalize appointment time to local wall-clock time.

        if details.preferred_time is not None:
            details.preferred_time = details.preferred_time.replace(tzinfo=None)

        return details

    # ======================================
    # DETECT MISSING INFORMATION
    # ======================================

    @staticmethod
    def get_missing_fields(details: ExtractedRepairDetails) -> list[DetailField]:

        missing = []

        if not details.problem or not details.problem.strip():

            missing.append(DetailField.PROBLEM)

        if not details.landmark or not details.landmark.strip():

            missing.append(DetailField.LANDMARK)

        if details.preferred_time is None:

            missing.append(DetailField.PREFERRED_TIME)

        return missing

    # ======================================
    # BUILD STRUCTURED RESULT
    # ======================================

    def build_result(
        self, request: DetailInput, details: ExtractedRepairDetails, **kwargs
    ) -> DetailResult:

        return DetailResult(
            run_id=request.run_id,
            visit_id=request.visit_id,
            customer_id=request.customer_id,
            details=details,
            missing_fields=self.get_missing_fields(details),
            **kwargs,
        )

    # ======================================
    # HANDLE CLARIFICATION
    # ======================================

    def clarify(
        self,
        request: DetailInput,
        details: ExtractedRepairDetails,
        message: str,
        reason: str,
    ) -> DetailResult:

        if request.clarification_attempts >= self.MAX_CLARIFICATIONS:

            return self.build_result(
                request,
                details,
                next_action=DetailAction.HUMAN_HANDOFF,
                message=CLARIFICATION_HANDOFF_MESSAGE,
                reason="Clarification limit exhausted",
                clarification_attempts=(request.clarification_attempts),
                human_handoff=True,
                handoff_reason=reason,
            )

        return self.build_result(
            request,
            details,
            next_action=DetailAction.CLARIFY,
            message=message,
            reason=reason,
            clarification_attempts=(request.clarification_attempts + 1),
        )

    # ======================================
    # EVALUATE EXTRACTED INFORMATION
    # ======================================

    @traceable(
        name="detail_agent.evaluate", run_type="chain", tags=["detail-agent", "routing"]
    )
    def evaluate(
        self, request: DetailInput, details: ExtractedRepairDetails
    ) -> DetailResult:

        # ----------------------------------
        # 1. SAFETY HAZARD
        # ----------------------------------

        if details.urgent:

            return self.build_result(
                request,
                details,
                next_action=DetailAction.HUMAN_HANDOFF,
                message=URGENT_SAFETY_MESSAGE,
                reason="Potential safety hazard",
                human_handoff=True,
                handoff_reason=(
                    details.urgency_reason or "Urgent appliance safety issue"
                ),
                do_not_call=(details.intent == DetailIntent.OPT_OUT),
            )

        # ----------------------------------
        # 2. OPT-OUT
        # ----------------------------------

        if details.intent == DetailIntent.OPT_OUT:

            return self.build_result(
                request,
                details,
                next_action=DetailAction.DECISION_AGENT,
                message=OPT_OUT_MESSAGE,
                reason="Customer requested no further calls",
                do_not_call=True,
                completed=True,
            )

        # ----------------------------------
        # 3. CANCELLATION
        # ----------------------------------

        if details.intent == DetailIntent.CANCEL:

            return self.build_result(
                request,
                details,
                next_action=DetailAction.DECISION_AGENT,
                message=CANCELLATION_MESSAGE,
                reason="Customer requested cancellation",
                completed=True,
            )

        # ----------------------------------
        # 4. CUSTOMER UNAVAILABLE
        # ----------------------------------

        if details.intent == DetailIntent.UNAVAILABLE:

            return self.clarify(
                request,
                details,
                message=UNAVAILABLE_MESSAGE,
                reason=(
                    "Customer unavailable; " "cancellation or rescheduling unclear"
                ),
            )

        # ----------------------------------
        # 5. FAQ QUESTION
        # ----------------------------------

        if details.faq_question and details.faq_question.strip():

            return self.build_result(
                request,
                details,
                next_action=DetailAction.RAG,
                message=("Let me check that information."),
                reason="Customer asked a service question",
                clarification_attempts=(request.clarification_attempts),
            )

        # ----------------------------------
        # 6. AMBIGUOUS TIME
        # ----------------------------------

        if details.ambiguous_time:

            return self.clarify(
                request,
                details,
                message=AMBIGUOUS_TIME_MESSAGE,
                reason="Preferred appointment time is unclear",
            )

        # ----------------------------------
        # 7. UNKNOWN INTENT
        # ----------------------------------

        if details.intent == DetailIntent.UNKNOWN:

            return self.clarify(
                request,
                details,
                message=UNKNOWN_INTENT_MESSAGE,
                reason="Customer intent is unclear",
            )

        # ----------------------------------
        # 8. MISSING INFORMATION
        # ----------------------------------

        missing = self.get_missing_fields(details)

        if missing:

            next_field = missing[0]

            return self.build_result(
                request,
                details,
                next_action=DetailAction.ASK_QUESTION,
                message=FIELD_QUESTIONS[next_field.value],
                reason=(f"Missing information: " f"{next_field.value}"),
                clarification_attempts=(request.clarification_attempts),
            )

        # ----------------------------------
        # 9. DETAILS COMPLETE
        # ----------------------------------

        return self.build_result(
            request,
            details,
            next_action=DetailAction.DECISION_AGENT,
            message=DETAILS_COMPLETE_MESSAGE,
            reason="All required information collected",
            completed=True,
        )

    # ======================================
    # MAIN AGENT EXECUTION
    # ======================================

    @traceable(
        name="detail_agent.process", run_type="chain", tags=["detail-agent", "llm"]
    )
    def process(self, request: DetailInput) -> DetailResult:

        safety_signal = self.detect_safety_signal(request)

        try:

            details = self.extract(request)

        except Exception:

            logger.exception(
                "Detail extraction failed for run=%s visit=%s",
                request.run_id,
                request.visit_id,
            )

            details = request.previous_details.model_copy(deep=True)

            # Safety fallback remains effective
            # even if Gemini is unavailable.

            if safety_signal or details.urgent:

                details.urgent = True

                details.urgency_reason = safety_signal or details.urgency_reason

                return self.evaluate(request, details)

            return self.build_result(
                request,
                details,
                next_action=DetailAction.HUMAN_HANDOFF,
                message=SYSTEM_FAILURE_MESSAGE,
                reason="LLM extraction failed",
                human_handoff=True,
                handoff_reason="Detail extraction failure",
            )

        # Additional deterministic safety guard.

        if safety_signal:

            details.urgent = True

            details.urgency_reason = details.urgency_reason or safety_signal

        return self.evaluate(request, details)
