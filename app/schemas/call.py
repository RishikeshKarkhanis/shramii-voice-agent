from enum import Enum

from pydantic import BaseModel, Field

# ==========================================
# CALL INTENTS
# ==========================================


class CallIntent(str, Enum):

    CONFIRM = "confirm"
    CANCEL = "cancel"
    RESCHEDULE = "reschedule"
    NO_ANSWER = "no_answer"
    INVALID = "invalid"
    OPT_OUT = "opt_out"
    UNKNOWN = "unknown"


# ==========================================
# CALL STATUS
# ==========================================


class CallStatus(str, Enum):

    ANSWERED = "answered"
    NO_ANSWER = "no_answer"
    INVALID = "invalid"
    FAILED = "failed"
    OPTED_OUT = "opted_out"


# ==========================================
# NEXT WORKFLOW ACTION
# ==========================================


class CallAction(str, Enum):

    DETAIL_AGENT = "detail_agent"
    DECISION_AGENT = "decision_agent"
    RETRY = "retry"
    HUMAN_HANDOFF = "human_handoff"
    END = "end"


# ==========================================
# INPUT SCHEMA
# ==========================================


class CallInput(BaseModel):

    run_id: str

    visit_id: int

    customer_id: int

    raw_response: str | None = None

    attempt_number: int = Field(default=1, ge=1)

    do_not_call: bool = False


# ==========================================
# OUTPUT SCHEMA
# ==========================================


class CallResult(BaseModel):

    run_id: str

    visit_id: int

    customer_id: int

    raw_response: str | None = None

    attempt_number: int

    intent: CallIntent

    call_status: CallStatus

    next_action: CallAction

    message: str

    reason: str

    human_handoff: bool = False

    do_not_call: bool = False

    skipped: bool = False


class CallExecutionInput(BaseModel):

    run_id: str = Field(min_length=1)

    visit_id: int = Field(gt=0)

    responses: list[str | None] = Field(default_factory=list)


class CallExecutionResult(BaseModel):

    run_id: str

    visit_id: int

    customer_id: int

    customer_name: str

    attempts: list[CallResult] = Field(default_factory=list)

    final_result: CallResult

    transcript_id: str | None = None

    logging_error: str | None = None
