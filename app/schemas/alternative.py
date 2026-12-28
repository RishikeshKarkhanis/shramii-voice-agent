from enum import Enum

from pydantic import BaseModel, Field

from app.schemas.decision import SlotOption


class AlternativeIntent(str, Enum):

    ACCEPT = "accept"
    DECLINE = "decline"
    AMBIGUOUS = "ambiguous"
    CANCEL = "cancel"
    OPT_OUT = "opt_out"
    URGENT = "urgent"


class AlternativeInput(BaseModel):

    run_id: str

    visit_id: int

    customer_id: int

    response: str

    alternatives: list[SlotOption] = Field(min_length=1)


class AlternativeSelection(BaseModel):

    intent: AlternativeIntent

    selected_slot_id: int | None = None

    reason: str


class AlternativeResult(BaseModel):

    intent: AlternativeIntent

    selected_slot: SlotOption | None = None

    reason: str

    error: str | None = None
