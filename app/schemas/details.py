from enum import Enum
from datetime import time

from pydantic import BaseModel, Field

from app.schemas.rag import RAGResult

# ==========================================
# CUSTOMER INTENT
# ==========================================


class DetailIntent(str, Enum):

    CONTINUE = "continue"

    CONFIRM = "confirm"

    CANCEL = "cancel"

    RESCHEDULE = "reschedule"

    OPT_OUT = "opt_out"

    UNAVAILABLE = "unavailable"

    UNKNOWN = "unknown"


# ==========================================
# CUSTOMER LANGUAGE
# ==========================================


class CustomerLanguage(str, Enum):

    ENGLISH = "english"

    HINDI = "hindi"

    HINGLISH = "hinglish"

    UNKNOWN = "unknown"


# ==========================================
# NEXT WORKFLOW ACTION
# ==========================================


class DetailAction(str, Enum):

    ASK_QUESTION = "ask_question"

    CLARIFY = "clarify"

    RAG = "rag"

    DECISION_AGENT = "decision_agent"

    HUMAN_HANDOFF = "human_handoff"


# ==========================================
# REQUIRED INFORMATION
# ==========================================


class DetailField(str, Enum):

    PROBLEM = "problem"

    LANDMARK = "landmark"

    PREFERRED_TIME = "preferred_time"


# ==========================================
# CONVERSATION MESSAGE
# ==========================================


class DetailMessage(BaseModel):

    role: str

    content: str


# ==========================================
# LLM STRUCTURED OUTPUT
# ==========================================


class ExtractedRepairDetails(BaseModel):

    appliance: str | None = Field(
        default=None,
        description=("Appliance mentioned by the customer. " "Null if not mentioned."),
    )

    problem: str | None = Field(
        default=None,
        description=(
            "Customer-reported appliance problem. "
            "Do not invent a technical diagnosis."
        ),
    )

    landmark: str | None = Field(
        default=None, description=("Address landmark provided by the customer.")
    )

    preferred_time: time | None = Field(
        default=None,
        description=(
            "Explicit preferred appointment time " "in 24-hour format. Null if unclear."
        ),
    )

    intent: DetailIntent = Field(
        default=DetailIntent.CONTINUE,
        description=("Latest customer intent based on " "the conversation."),
    )

    language: CustomerLanguage = Field(default=CustomerLanguage.UNKNOWN)

    urgent: bool = Field(
        default=False,
        description=(
            "True if the customer reports a potential "
            "safety hazard such as burning smell, "
            "smoke, sparks or electric shock."
        ),
    )

    urgency_reason: str | None = Field(
        default=None, description=("Reason for detecting a safety hazard.")
    )

    faq_question: str | None = Field(
        default=None,
        description=(
            "An unanswered service-related question " "asked by the customer."
        ),
    )

    ambiguous_time: bool = Field(
        default=False,
        description=(
            "True when the customer mentions a time "
            "without providing a clear appointment slot."
        ),
    )


# ==========================================
# DETAIL AGENT INPUT
# ==========================================


class DetailInput(BaseModel):

    run_id: str

    visit_id: int

    customer_id: int

    appliance: str

    original_time: time | None = None

    conversation: list[DetailMessage] = Field(default_factory=list)

    previous_details: ExtractedRepairDetails = Field(
        default_factory=ExtractedRepairDetails
    )

    clarification_attempts: int = Field(default=0, ge=0)


# ==========================================
# DETAIL AGENT OUTPUT
# ==========================================


class DetailResult(BaseModel):

    run_id: str

    visit_id: int

    customer_id: int

    details: ExtractedRepairDetails

    missing_fields: list[DetailField] = Field(default_factory=list)

    next_action: DetailAction

    message: str

    reason: str

    clarification_attempts: int = 0

    human_handoff: bool = False

    handoff_reason: str | None = None

    do_not_call: bool = False

    completed: bool = False


# ==========================================
# COMPLETE CONVERSATION INPUT
# ==========================================


class DetailExecutionInput(BaseModel):

    run_id: str = Field(min_length=1)

    visit_id: int = Field(gt=0)

    responses: list[str] = Field(default_factory=list)

    initial_intent: DetailIntent = DetailIntent.CONFIRM


# ==========================================
# COMPLETE CONVERSATION OUTPUT
# ==========================================


class DetailExecutionResult(BaseModel):

    run_id: str

    visit_id: int

    customer_id: int

    turns: list[DetailResult] = Field(default_factory=list)

    final_result: DetailResult

    conversation: list[DetailMessage] = Field(default_factory=list)

    transcript_id: str | None = None

    extracted_details_id: str | None = None

    logging_error: str | None = None

    rag_results: list[RAGResult] = Field(default_factory=list)


class DetailConversationState(BaseModel):

    run_id: str

    visit_id: int

    customer_id: int

    appliance: str

    original_time: time | None = None

    details: ExtractedRepairDetails = Field(default_factory=ExtractedRepairDetails)

    conversation: list[DetailMessage] = Field(default_factory=list)

    turns: list[DetailResult] = Field(default_factory=list)

    clarification_attempts: int = 0

    turn_count: int = 0

    completed: bool = False

    paused_for_rag: bool = False

    final_result: DetailResult | None = None
