from unittest.mock import Mock

from app.graph.state import create_initial_state

from app.graph.nodes.rag_node import RAGNode

from app.schemas.handoff import HandoffCategory


def create_state():

    state = create_initial_state(
        run_id="GRAPH-TEST",
        visit_id=1,
        call_responses=["1"],
        detail_responses=["What is the AC servicing cost?"],
    )

    state["customer_id"] = 1

    state["visited_nodes"] = ["calling", "detail"]

    conversation = Mock(
        customer_id=1, completed=False, paused_for_rag=True, final_result=None
    )

    conversation.model_copy.return_value = conversation

    state["detail_state"] = conversation

    return state


def create_node(answer_found=True, human_handoff=False, error=None):

    conversation_service = Mock()
    detail_workflow = Mock()

    rag_result = Mock(
        answer="AC servicing costs Rs. 599.",
        answer_found=answer_found,
        human_handoff=human_handoff,
        reason="FAQ retrieval result",
        error=error,
    )

    detail_workflow.resolve_faq.return_value = rag_result

    def resume(conversation, answer, answer_found):

        conversation.paused_for_rag = False

        if not answer_found:

            conversation.completed = True

            conversation.final_result = Mock(
                reason="FAQ answer unavailable", human_handoff=True
            )

    conversation_service.resume_after_rag.side_effect = resume

    def escalate(conversation, reason):

        conversation.completed = True

        conversation.paused_for_rag = False

        conversation.final_result = Mock(reason=reason, human_handoff=True)

    conversation_service.escalate.side_effect = escalate

    node = RAGNode(
        conversation_service=conversation_service, detail_workflow=detail_workflow
    )

    return (node, conversation_service, detail_workflow)


# ======================================
# TEST 1: SUCCESSFUL FAQ
# ======================================


def test_successful_faq():

    node, cs, workflow = create_node()

    updates = node(create_state())

    assert updates["next_node"] == "detail"

    assert updates["faq_requests"] == 1

    assert len(updates["rag_results"]) == 1

    workflow.resolve_faq.assert_called_once()

    cs.resume_after_rag.assert_called_once()


# ======================================
# TEST 2: CONVERSATION RESUMPTION
# ======================================


def test_conversation_resumption():

    node, cs, workflow = create_node()

    updates = node(create_state())

    conversation = updates["detail_state"]

    assert conversation.paused_for_rag is False

    assert conversation.completed is False

    kwargs = cs.resume_after_rag.call_args.kwargs

    assert kwargs["answer_found"] is True


# ======================================
# TEST 3: UNKNOWN FAQ
# ======================================


def test_unknown_faq():

    node, cs, workflow = create_node(answer_found=False, human_handoff=True)

    updates = node(create_state())

    assert updates["next_node"] == "detail"

    assert updates["detail_state"].completed is True

    assert updates["detail_state"].final_result.human_handoff is True


# ======================================
# TEST 4: FAQ REQUEST COUNTER
# ======================================


def test_faq_counter():

    node, cs, workflow = create_node()

    state = create_state()

    state["faq_requests"] = 1

    updates = node(state)

    assert updates["faq_requests"] == 2


# ======================================
# TEST 5: FAQ LIMIT
# ======================================


def test_faq_limit():

    node, cs, workflow = create_node()

    state = create_state()

    state["faq_requests"] = 3

    updates = node(state)

    workflow.resolve_faq.assert_not_called()

    cs.escalate.assert_called_once()

    assert updates["next_node"] == "detail"

    assert updates["detail_state"].completed is True


# ======================================
# TEST 6: MISSING CONVERSATION
# ======================================


def test_missing_conversation():

    node, cs, workflow = create_node()

    state = create_state()

    state["detail_state"] = None

    updates = node(state)

    assert updates["next_node"] == "handoff"

    assert updates["human_handoff"] is True

    assert updates["handoff_category"] == HandoffCategory.SYSTEM_FAILURE

    workflow.resolve_faq.assert_not_called()


# ======================================
# TEST 7: RAG PIPELINE ERROR
# ======================================


def test_rag_pipeline_error():

    node, cs, workflow = create_node(
        answer_found=False, human_handoff=True, error="ServiceUnavailable"
    )

    updates = node(create_state())

    assert updates["next_node"] == "detail"

    assert len(updates["errors"]) == 1

    assert updates["detail_state"].completed is True

    assert (
        updates["detail_state"].final_result.reason == "RAG pipeline execution failed"
    )


# ======================================
# TEST 8: UNEXPECTED EXCEPTION
# ======================================


def test_unexpected_exception():

    node, cs, workflow = create_node()

    workflow.resolve_faq.side_effect = RuntimeError("Vector store unavailable")

    updates = node(create_state())

    assert updates["next_node"] == "detail"

    assert len(updates["errors"]) == 1

    assert updates["detail_state"].completed is True

    cs.escalate.assert_called_once()


# ======================================
# TEST 9: VISITED NODE TRACKING
# ======================================


def test_visited_nodes():

    node, cs, workflow = create_node()

    state = create_state()

    updates = node(state)

    assert updates["visited_nodes"] == ["calling", "detail", "rag"]

    assert state["visited_nodes"] == ["calling", "detail"]


# ======================================
# TEST 10: PRESERVE PREVIOUS RAG RESULTS
# ======================================


def test_preserve_previous_rag_results():

    node, cs, workflow = create_node()

    state = create_state()

    previous_result = Mock()

    state["rag_results"] = [previous_result]

    updates = node(state)

    assert len(updates["rag_results"]) == 2

    assert updates["rag_results"][0] is previous_result

    assert len(state["rag_results"]) == 1


# ======================================
# TEST 11: COMPLETED CONVERSATION
# ======================================


def test_completed_conversation():

    node, cs, workflow = create_node()

    state = create_state()

    state["detail_state"].completed = True

    updates = node(state)

    assert updates["next_node"] == "detail"

    workflow.resolve_faq.assert_not_called()


# ======================================
# TEST 12: HANDOFF OVERRIDES ANSWER
# ======================================


def test_handoff_overrides_answer():

    node, cs, workflow = create_node(answer_found=True, human_handoff=True)

    updates = node(create_state())

    kwargs = cs.resume_after_rag.call_args.kwargs

    assert kwargs["answer_found"] is False

    assert updates["detail_state"].completed is True
