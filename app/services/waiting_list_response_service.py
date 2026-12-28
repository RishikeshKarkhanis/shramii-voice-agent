import re

from app.agents.calling_agent import CallingAgent

from app.schemas.waiting_list import WaitingListIntent, WaitingListResponse


class WaitingListResponseService:

    OPT_OUT_PHRASES = (
        "do not call me again",
        "don't call me again",
        "stop calling me",
        "never call me again",
        "do not contact me",
        "remove me from your list",
        "mujhe call mat karna",
        "dobara call mat karna",
        "फोन मत करना",
        "मुझे दोबारा फोन मत करना",
    )

    ACCEPT_PATTERNS = (
        r"yes",
        r"yes,?\s+9 am works for me",
        r"yes,?\s+i can accept the available slot",
        r"yes,?\s+10 am works for me",
        r"yes,?\s+i am available",
        r"i accept",
        r"haan",
        r"haan,?\s+theek hai",
        r"हाँ",
        r"हाँ,?\s+ठीक है",
    )

    DECLINE_PATTERNS = (
        r"no",
        r"no thanks",
        r"no,?\s+thank you",
        r"i decline",
        r"i cannot accept this slot",
        r"nahi",
        r"नहीं",
    )

    def __init__(self):
        self.calling_agent = CallingAgent()

    @staticmethod
    def normalize(response: str) -> str:
        response = response.casefold().strip()
        response = re.sub(r"\s+", " ", response)
        return response.rstrip(".!?")

    def interpret(self, response: str | None) -> WaitingListResponse:

        if response is None or not response.strip():
            return WaitingListResponse(
                intent=WaitingListIntent.NO_ANSWER,
                raw_response=response,
                reason="Waiting customer did not respond",
            )

        normalized = self.normalize(response)

        if (self.calling_agent.is_opt_out(response) or normalized in self.OPT_OUT_PHRASES):
            return WaitingListResponse(
                intent=WaitingListIntent.OPT_OUT,
                raw_response=response,
                reason="Customer requested no further calls",
            )
            return WaitingListResponse(
                intent=WaitingListIntent.OPT_OUT,
                raw_response=response,
                reason="Customer requested no further calls",
            )

        if any(re.fullmatch(pattern, normalized) for pattern in self.DECLINE_PATTERNS):
            return WaitingListResponse(
                intent=WaitingListIntent.DECLINE,
                raw_response=response,
                reason="Customer declined the offered slot",
            )

        if any(re.fullmatch(pattern, normalized) for pattern in self.ACCEPT_PATTERNS):
            return WaitingListResponse(
                intent=WaitingListIntent.ACCEPT,
                raw_response=response,
                reason="Customer accepted the offered slot",
            )

        return WaitingListResponse(
            intent=WaitingListIntent.AMBIGUOUS,
            raw_response=response,
            reason="Customer acceptance could not be established",
        )
