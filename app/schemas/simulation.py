from datetime import date

from pydantic import BaseModel, Field

from app.schemas.decision import DecisionInput, BatchDecisionResult

# ======================================
# SIMULATED CUSTOMER RESPONSES
# ======================================


class CustomerScenario(BaseModel):

    visit_id: int = Field(gt=0)

    scenario: str

    call_responses: list[str | None]

    detail_responses: list[str] = Field(default_factory=list)

    alternative_responses: list[str] = Field(default_factory=list)


class WaitingListScenario(BaseModel):

    waiting_list_id: int = Field(gt=0)

    response: str | None = None


# ======================================
# SIMULATION DATASET
# ======================================


class SimulationScenario(BaseModel):

    name: str

    visits: list[CustomerScenario]

    waiting_list_responses: list[WaitingListScenario] = Field(default_factory=list)


# ======================================
# CUSTOMER WORKFLOW RESULT
# ======================================


class CustomerWorkflowResult(BaseModel):

    visit_id: int

    customer_id: int | None = None

    scenario: str

    completed: bool = False

    decision: DecisionInput | None = None

    visited_nodes: list[str] = Field(default_factory=list)

    human_handoff: bool = False

    errors: list[str] = Field(default_factory=list)


# ======================================
# COMPLETE SIMULATION RESULT
# ======================================


class SimulationResult(BaseModel):

    run_id: str

    scenario_name: str

    schedule_date: date

    total_customers: int = 0

    completed_workflows: int = 0

    failed_workflows: int = 0

    customer_results: list[CustomerWorkflowResult] = Field(default_factory=list)

    batch_result: BatchDecisionResult | None = None

    final_schedule: list[dict] = Field(default_factory=list)

    errors: list[str] = Field(default_factory=list)

    success: bool = False
