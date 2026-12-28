from enum import Enum

from pydantic import BaseModel


class WaitingListIntent(str, Enum):
    ACCEPT = "accept"
    DECLINE = "decline"
    NO_ANSWER = "no_answer"
    AMBIGUOUS = "ambiguous"
    OPT_OUT = "opt_out"


class WaitingListResponse(BaseModel):
    intent: WaitingListIntent
    raw_response: str | None = None
    reason: str
