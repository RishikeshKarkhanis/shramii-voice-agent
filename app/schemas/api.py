from datetime import date, time
from typing import Any

from pydantic import BaseModel, Field

from datetime import datetime

from pydantic import BaseModel, Field, ConfigDict

# ======================================
# STANDARD ERROR RESPONSE
# ======================================


class ErrorResponse(BaseModel):

    success: bool = False

    message: str

    error_code: str | None = None


# ======================================
# VISIT RESPONSE
# ======================================


class VisitResponse(BaseModel):

    visit_id: int

    customer_id: int

    customer_name: str

    appliance: str

    problem: str | None = None

    address: str

    landmark: str | None = None

    visit_date: date

    preferred_time: time | None = None

    status: str

    do_not_call: bool = False

    technician_name: str | None = None

    scheduled_time: time | None = None


class TomorrowVisitsResponse(BaseModel):

    schedule_date: date

    total_visits: int

    visits: list[VisitResponse]


# ======================================
# BATCH SIMULATION REQUEST
# ======================================


class BatchSimulationRequest(BaseModel):

    model_config = ConfigDict(
        json_schema_extra={"examples": [{"scenario_name": "default"}]}
    )

    scenario_name: str = Field(
        default="default",
        pattern=r"^default$",
        description="Predefined simulation scenario",
    )


# ======================================
# INDIVIDUAL SIMULATION REQUEST
# ======================================


class IndividualSimulationRequest(BaseModel):

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "call_responses": ["7", "1"],
                    "detail_responses": [
                        "Mera AC cooling nahi kar raha hai.",
                        "C21 Mall ke paas.",
                        "Subah 9 baje theek hai.",
                    ],
                    "alternative_responses": [],
                },
                {
                    "call_responses": ["1"],
                    "detail_responses": ["AC se jalne ki smell aa rahi hai."],
                    "alternative_responses": [],
                },
                {
                    "call_responses": [None],
                    "detail_responses": [],
                    "alternative_responses": [],
                },
                {
                    "call_responses": ["Do not call me again."],
                    "detail_responses": [],
                    "alternative_responses": [],
                },
            ]
        }
    )

    call_responses: list[str | None] = Field(
        min_length=1,
        max_length=3,
        description=(
            "Customer DTMF or text responses. " "Use null to simulate no answer."
        ),
    )

    detail_responses: list[str] = Field(
        default_factory=list,
        max_length=8,
        description=("Free-text customer responses " "in Hindi or English."),
    )

    alternative_responses: list[str] = Field(
        default_factory=list,
        max_length=2,
        description=(
            "Responses to alternative scheduling options. "
            "Used during batch decision processing."
        ),
    )


# ======================================
# SCHEDULE RESPONSE
# ======================================


class AppointmentResponse(BaseModel):

    visit_id: int

    customer_id: int

    customer_name: str

    address: str

    landmark: str | None = None

    appliance: str

    problem: str | None = None

    start_time: time

    end_time: time

    visit_status: str

    reason: str


class TechnicianScheduleResponse(BaseModel):

    technician_id: int

    technician_name: str

    specialization: str

    appointments: list[AppointmentResponse]


class DailyScheduleResponse(BaseModel):

    schedule_date: date

    total_appointments: int

    total_technicians: int

    technicians: list[TechnicianScheduleResponse]


# ======================================
# HUMAN HANDOFF RESPONSE
# ======================================


class HumanHandoffResponse(BaseModel):

    handoff_id: str

    run_id: str

    visit_id: int

    customer_id: int

    category: str

    priority: str

    reason: str

    status: str

    created_at: datetime


class HandoffListResponse(BaseModel):

    total_handoffs: int

    handoffs: list[HumanHandoffResponse]


# ======================================
# AUDIT LOG RESPONSE
# ======================================


class RunLogsResponse(BaseModel):

    run_id: str

    transcripts: list[dict[str, Any]] = Field(default_factory=list)

    extracted_details: list[dict[str, Any]] = Field(default_factory=list)

    decisions: list[dict[str, Any]] = Field(default_factory=list)

    waiting_list_logs: list[dict[str, Any]] = Field(default_factory=list)

    human_handoffs: list[dict[str, Any]] = Field(default_factory=list)


from app.schemas.decision import DecisionInput


class IndividualSimulationResponse(BaseModel):

    run_id: str

    visit_id: int

    customer_id: int | None = None

    completed: bool = False

    visited_nodes: list[str] = Field(default_factory=list)

    decision: DecisionInput | None = None

    human_handoff: bool = False

    handoff_category: str | None = None

    handoff_reason: str | None = None

    errors: list[str] = Field(default_factory=list)

    scheduling_applied: bool = False

    success: bool = False
