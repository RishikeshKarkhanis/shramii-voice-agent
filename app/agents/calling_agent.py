import re
import unicodedata

from app.schemas.call import CallInput, CallResult, CallIntent, CallStatus, CallAction

from langsmith import traceable

from app.prompts.calling_prompt import (
    CONFIRM_MESSAGE,
    CANCEL_MESSAGE,
    RESCHEDULE_MESSAGE,
    INVALID_MESSAGE,
    NO_ANSWER_MESSAGE,
    OPT_OUT_MESSAGE,
    HANDOFF_MESSAGE,
    SKIPPED_MESSAGE,
)


class CallingAgent:

    # Initial attempt + 2 retries
    MAX_ATTEMPTS = 3

    DTMF_MAPPING = {
        "1": CallIntent.CONFIRM,
        "2": CallIntent.CANCEL,
        "3": CallIntent.RESCHEDULE,
    }

    OPT_OUT_PHRASES = (
        "do not call me again",
        "don't call me again",
        "dont call me again",
        "stop calling me",
        "never call me again",
        "do not contact me",
        "remove me from your calling list",
        "mujhe dobara call mat karna",
        "mujhe call mat karo",
        "phone mat karna",
        "मुझे दोबारा कॉल मत करना",
        "मुझे कॉल मत करो",
    )

    # ======================================
    # NORMALIZE RESPONSE
    # ======================================

    @staticmethod
    def normalize_response(response: str) -> str:

        response = unicodedata.normalize("NFKC", response)

        response = response.casefold()

        response = response.replace("’", "'")

        response = re.sub(r"[.,!?;:]", " ", response)

        return " ".join(response.split())

    # ======================================
    # DETECT OPT-OUT
    # ======================================

    def is_opt_out(self, response: str) -> bool:
        normalized = " ".join(response.casefold().split())
        return any(phrase.casefold() in normalized for phrase in self.OPT_OUT_PHRASES)

    # ======================================
    # INTERPRET RESPONSE
    # ======================================

    def interpret_response(self, response: str | None) -> CallIntent:

        if response is None:

            return CallIntent.NO_ANSWER

        normalized = self.normalize_response(response)

        if not normalized:

            return CallIntent.INVALID

        if self.is_opt_out(normalized):

            return CallIntent.OPT_OUT

        return self.DTMF_MAPPING.get(normalized, CallIntent.INVALID)

    # ======================================
    # BUILD RESULT
    # ======================================

    @staticmethod
    def build_result(call: CallInput, **kwargs) -> CallResult:

        return CallResult(
            run_id=call.run_id,
            visit_id=call.visit_id,
            customer_id=call.customer_id,
            raw_response=call.raw_response,
            attempt_number=call.attempt_number,
            **kwargs
        )

    # ======================================
    # MAIN AGENT EXECUTION
    # ======================================

    @traceable(
        name="calling_agent.process",
        run_type="chain",
        tags=["calling-agent", "deterministic"],
    )
    def process(self, call: CallInput) -> CallResult:

        # ----------------------------------
        # Existing opt-out
        # ----------------------------------

        if call.do_not_call:

            return self.build_result(
                call,
                intent=CallIntent.OPT_OUT,
                call_status=CallStatus.OPTED_OUT,
                next_action=CallAction.END,
                message=SKIPPED_MESSAGE,
                reason="Customer previously opted out",
                do_not_call=True,
                skipped=True,
            )

        intent = self.interpret_response(call.raw_response)

        # ----------------------------------
        # CONFIRM
        # ----------------------------------

        if intent == CallIntent.CONFIRM:

            return self.build_result(
                call,
                intent=intent,
                call_status=CallStatus.ANSWERED,
                next_action=CallAction.DETAIL_AGENT,
                message=CONFIRM_MESSAGE,
                reason="Customer pressed 1",
            )

        # ----------------------------------
        # CANCEL
        # ----------------------------------

        if intent == CallIntent.CANCEL:

            return self.build_result(
                call,
                intent=intent,
                call_status=CallStatus.ANSWERED,
                next_action=CallAction.DECISION_AGENT,
                message=CANCEL_MESSAGE,
                reason="Customer pressed 2",
            )

        # ----------------------------------
        # RESCHEDULE
        # ----------------------------------

        if intent == CallIntent.RESCHEDULE:

            return self.build_result(
                call,
                intent=intent,
                call_status=CallStatus.ANSWERED,
                next_action=CallAction.DETAIL_AGENT,
                message=RESCHEDULE_MESSAGE,
                reason="Customer pressed 3",
            )

        # ----------------------------------
        # NO ANSWER
        # ----------------------------------

        if intent == CallIntent.NO_ANSWER:

            return self.build_result(
                call,
                intent=intent,
                call_status=CallStatus.NO_ANSWER,
                next_action=CallAction.DECISION_AGENT,
                message=NO_ANSWER_MESSAGE,
                reason="Customer did not answer",
            )

        # ----------------------------------
        # OPT-OUT
        # ----------------------------------

        if intent == CallIntent.OPT_OUT:

            return self.build_result(
                call,
                intent=intent,
                call_status=CallStatus.OPTED_OUT,
                next_action=CallAction.DECISION_AGENT,
                message=OPT_OUT_MESSAGE,
                reason="Customer requested no further calls",
                do_not_call=True,
            )

        # ----------------------------------
        # INVALID RESPONSE
        # ----------------------------------

        if call.attempt_number < self.MAX_ATTEMPTS:

            return self.build_result(
                call,
                intent=CallIntent.INVALID,
                call_status=CallStatus.INVALID,
                next_action=CallAction.RETRY,
                message=INVALID_MESSAGE,
                reason="Unsupported customer response",
            )

        # ----------------------------------
        # MAXIMUM RETRIES EXHAUSTED
        # ----------------------------------

        return self.build_result(
            call,
            intent=CallIntent.INVALID,
            call_status=CallStatus.INVALID,
            next_action=CallAction.HUMAN_HANDOFF,
            message=HANDOFF_MESSAGE,
            reason="Maximum response attempts exhausted",
            human_handoff=True,
        )
