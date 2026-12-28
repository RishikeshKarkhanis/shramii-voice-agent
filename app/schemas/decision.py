from enum import Enum
from datetime import date, time

from pydantic import BaseModel, Field

from app.schemas.handoff import HandoffCategory

# ======================================
# CUSTOMER INTENT
# ======================================


class DecisionIntent(str, Enum):

    CONFIRM = "confirm"

    CANCEL = "cancel"

    RESCHEDULE = "reschedule"

    NO_ANSWER = "no_answer"

    OPT_OUT = "opt_out"

    HUMAN_HANDOFF = "human_handoff"

    UNKNOWN = "unknown"


# ======================================
# DECISION ACTION
# ======================================


class DecisionAction(str, Enum):

    CONFIRMED = "confirmed"

    CANCELLED = "cancelled"

    RESCHEDULED = "rescheduled"

    PENDING = "pending"

    OFFER_ALTERNATIVES = "offer_alternatives"

    OPTED_OUT = "opted_out"

    HUMAN_HANDOFF = "human_handoff"

    WAITLIST_ALLOCATED = "waitlist_allocated"

    WAITLIST_DECLINED = "waitlist_declined"

    WAITLIST_PENDING = "waitlist_pending"


# ======================================
# SLOT INFORMATION
# ======================================


class SlotOption(BaseModel):

    slot_id: int

    technician_id: int

    technician_name: str

    specialization: str

    slot_date: date

    start_time: time

    end_time: time


# ======================================
# DECISION INPUT
# ======================================


class DecisionInput(BaseModel):

    run_id: str = Field(min_length=1)

    visit_id: int = Field(gt=0)

    customer_id: int = Field(gt=0)

    intent: DecisionIntent

    appliance: str

    problem: str | None = None

    landmark: str | None = None

    preferred_time: time | None = None

    urgent: bool = False

    urgency_reason: str | None = None

    do_not_call: bool = False

    human_handoff: bool = False

    handoff_category: HandoffCategory | None = None

    handoff_reason: str | None = None

    alternative_responses: list[str] = Field(default_factory=list)


# ======================================
# DECISION RESULT
# ======================================


class DecisionResult(BaseModel):

    run_id: str

    visit_id: int

    customer_id: int

    intent: DecisionIntent

    action: DecisionAction

    reason: str = Field(min_length=1)

    message: str

    original_slot: SlotOption | None = None

    assigned_slot: SlotOption | None = None

    released_slot: SlotOption | None = None

    alternatives: list[SlotOption] = Field(default_factory=list)

    human_handoff: bool = False

    handoff_category: HandoffCategory | None = None

    handoff_reason: str | None = None

    urgent: bool = False

    do_not_call: bool = False

    success: bool = True

    error: str | None = None


# ======================================
# WAITING LIST INPUT
# ======================================


class WaitingListInput(BaseModel):

    run_id: str = Field(min_length=1)

    waiting_list_id: int = Field(gt=0)

    response: str | None = None


# ======================================
# WAITING LIST RESULT
# ======================================


class WaitingListResult(BaseModel):

    run_id: str

    waiting_list_id: int

    customer_id: int

    visit_id: int | None = None

    action: DecisionAction

    reason: str

    assigned_slot: SlotOption | None = None

    raw_response: str | None = None

    success: bool = True

    error: str | None = None


# ======================================
# BATCH SCHEDULING INPUT
# ======================================


class BatchDecisionInput(BaseModel):

    run_id: str = Field(min_length=1)

    schedule_date: date

    decisions: list[DecisionInput] = Field(default_factory=list)

    waiting_list_responses: list[WaitingListInput] = Field(default_factory=list)


# ======================================
# BATCH SCHEDULING RESULT
# ======================================


class BatchDecisionResult(BaseModel):

    run_id: str

    schedule_date: date

    decisions: list[DecisionResult] = Field(default_factory=list)

    waiting_list_results: list[WaitingListResult] = Field(default_factory=list)

    released_slots: list[SlotOption] = Field(default_factory=list)

    total_confirmed: int = 0

    total_cancelled: int = 0

    total_rescheduled: int = 0

    total_pending: int = 0

    total_opted_out: int = 0

    total_handoffs: int = 0

    total_waitlist_allocated: int = 0

    errors: list[str] = Field(default_factory=list)
