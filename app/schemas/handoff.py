from enum import Enum

from pydantic import BaseModel, Field


class HandoffCategory(str, Enum):

    URGENT_SAFETY = "urgent_safety"

    UNKNOWN_FAQ = "unknown_faq"

    AMBIGUOUS_RESPONSE = "ambiguous_response"

    SCHEDULING_CONFLICT = "scheduling_conflict"

    INVALID_RESPONSE = "invalid_response"

    SYSTEM_FAILURE = "system_failure"


class HandoffPriority(str, Enum):

    NORMAL = "normal"

    HIGH = "high"


class HandoffInput(BaseModel):

    run_id: str = Field(min_length=1)

    visit_id: int = Field(gt=0)

    customer_id: int = Field(gt=0)

    category: HandoffCategory

    reason: str = Field(min_length=1)

    priority: HandoffPriority = HandoffPriority.NORMAL


class HandoffResult(BaseModel):

    run_id: str

    visit_id: int

    customer_id: int

    category: HandoffCategory

    priority: HandoffPriority

    reason: str

    handoff_id: str | None = None

    saved: bool = False

    error: str | None = None
