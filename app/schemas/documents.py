from datetime import datetime, timezone
from typing import Literal, Any

from pydantic import BaseModel, Field


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


# ==========================================
# BASE DOCUMENT
# ==========================================


class BaseDocument(BaseModel):

    run_id: str
    visit_id: int
    customer_id: int

    created_at: datetime = Field(default_factory=utc_now)


# ==========================================
# 1. CALL TRANSCRIPTS
# ==========================================


class TranscriptMessage(BaseModel):

    role: Literal["agent", "customer", "system"]

    content: str

    timestamp: datetime = Field(default_factory=utc_now)


class CallTranscript(BaseDocument):

    agent: Literal["calling_agent", "detail_agent"]

    messages: list[TranscriptMessage] = Field(default_factory=list)

    language: Literal["english", "hindi", "hinglish", "unknown"] = "unknown"

    call_status: Literal["completed", "no_answer", "failed", "opted_out"]


# ==========================================
# 2. EXTRACTED DETAILS
# ==========================================


class ExtractedDetails(BaseDocument):

    model: str

    extracted_json: dict[str, Any]

    raw_input: str

    urgent: bool = False

    needs_clarification: bool = False


# ==========================================
# 3. DECISION LOGS
# ==========================================


class DecisionLog(BaseDocument):

    agent: str = "decision_agent"

    decision: str

    reason: str = Field(min_length=1)

    human_handoff: bool = False

    priority: Literal["normal", "high"] = "normal"

    metadata: dict[str, Any] = Field(default_factory=dict)


# ==========================================
# 4. HUMAN HANDOFFS
# ==========================================


class HumanHandoff(BaseDocument):

    priority: Literal["normal", "high"] = "normal"

    category: Literal[
        "urgent_safety",
        "unknown_faq",
        "ambiguous_response",
        "scheduling_conflict",
        "invalid_response",
        "system_failure",
    ]

    reason: str = Field(min_length=1)

    status: Literal["pending", "in_progress", "resolved"] = "pending"

    resolved_at: datetime | None = None

    resolution: str | None = None


class WaitingListLog(BaseModel):
    run_id: str
    waiting_list_id: int
    customer_id: int
    visit_id: int | None = None
    raw_response: str | None = None
    decision: str
    reason: str
    human_handoff: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=utc_now)
