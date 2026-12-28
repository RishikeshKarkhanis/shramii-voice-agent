from app.graph.state import CustomerGraphState

# ======================================
# CALLING NODE ROUTING
# ======================================


def route_after_calling(state: CustomerGraphState) -> str:

    next_node = state["next_node"]

    allowed_routes = {"detail", "decision", "handoff", "end"}

    if next_node not in allowed_routes:

        raise ValueError(f"Invalid Calling Node route: {next_node}")

    return next_node


# ======================================
# DETAIL NODE ROUTING
# ======================================


def route_after_detail(state: CustomerGraphState) -> str:

    next_node = state["next_node"]

    allowed_routes = {"detail", "rag", "decision", "handoff"}

    if next_node not in allowed_routes:

        raise ValueError(f"Invalid Detail Node route: {next_node}")

    return next_node


# ======================================
# RAG NODE ROUTING
# ======================================


def route_after_rag(state: CustomerGraphState) -> str:

    next_node = state["next_node"]

    allowed_routes = {"detail", "handoff"}

    if next_node not in allowed_routes:

        raise ValueError(f"Invalid RAG Node route: {next_node}")

    return next_node
