from typing import TypedDict, Literal

from app.schemas.call import CallExecutionResult

from app.schemas.details import DetailConversationState, DetailExecutionResult

from app.schemas.rag import RAGResult

from app.schemas.decision import DecisionInput

from app.schemas.handoff import HandoffCategory

# ======================================
# GRAPH ROUTES
# ======================================

GraphRoute = Literal["calling", "detail", "rag", "decision", "handoff", "end"]


# ======================================
# CUSTOMER GRAPH STATE
# ======================================


class CustomerGraphState(TypedDict):

    # Run identification

    run_id: str
    visit_id: int
    customer_id: int | None

    # Simulated customer inputs

    call_responses: list[str | None]
    detail_responses: list[str]
    alternative_responses: list[str]

    # Calling Agent output

    call_result: CallExecutionResult | None

    # Detail Agent state

    detail_state: DetailConversationState | None
    detail_result: DetailExecutionResult | None

    # Conversation management

    detail_response_index: int
    faq_requests: int

    # RAG output

    rag_results: list[RAGResult]

    # Human handoff

    human_handoff: bool
    handoff_category: HandoffCategory | None
    handoff_reason: str | None

    # Final scheduling request

    decision_input: DecisionInput | None

    # Workflow control

    next_node: GraphRoute
    completed: bool

    # Debugging and observability

    visited_nodes: list[str]
    errors: list[str]


# ======================================
# INITIAL STATE FACTORY
# ======================================


def create_initial_state(
    run_id: str,
    visit_id: int,
    call_responses: list[str | None],
    detail_responses: list[str] | None = None,
    alternative_responses: list[str] | None = None,
) -> CustomerGraphState:

    return CustomerGraphState(
        run_id=run_id,
        visit_id=visit_id,
        customer_id=None,
        call_responses=list(call_responses),
        detail_responses=list(detail_responses or []),
        alternative_responses=list(alternative_responses or []),
        call_result=None,
        detail_state=None,
        detail_result=None,
        detail_response_index=0,
        faq_requests=0,
        rag_results=[],
        human_handoff=False,
        handoff_category=None,
        handoff_reason=None,
        decision_input=None,
        next_node="calling",
        completed=False,
        visited_nodes=[],
        errors=[],
    )
