import pandas as pd
import streamlit as st

from frontend.api_client import APIClient, APIError

from frontend.components.common import (
    render_header,
    render_error,
    render_metrics,
    extract_records,
)


def parse_responses(text: str):

    return [line.strip() for line in text.splitlines() if line.strip()]


def parse_call_responses(text: str):

    responses = parse_responses(text)

    return [
        None if response.lower() in {"none", "null", "no_answer"} else response
        for response in responses
    ]


def format_status(value):

    return str(value or "unknown").replace("_", " ").title()


def invalidate_dashboard():

    from frontend.views.overview import fetch_dashboard_data

    fetch_dashboard_data.clear()


def render_workflow_path(nodes):

    st.subheader("Workflow Execution")

    if not nodes:

        st.info("No workflow execution data.")
        return

    path = " → ".join(format_status(node) for node in nodes)

    st.code(path, language=None)


def render_customer_result(result):

    st.divider()

    st.subheader("Simulation Result")

    if result.get("success"):

        st.success("Customer simulation completed.")

    else:

        st.error("Customer simulation encountered an error.")

    st.caption(f"Run ID: {result.get('run_id', 'N/A')}")

    render_metrics(
        [
            {"label": "Visit ID", "value": result.get("visit_id", "N/A")},
            {
                "label": "Workflow",
                "value": ("Completed" if result.get("completed") else "Incomplete"),
            },
            {
                "label": "Human Handoff",
                "value": (
                    "Required" if result.get("human_handoff") else "Not Required"
                ),
            },
        ]
    )

    render_workflow_path(result.get("visited_nodes", []))

    decision = result.get("decision") or {}

    st.subheader("Decision")

    st.write("**Intent:**", format_status(decision.get("intent")))

    if decision.get("preferred_time"):

        st.write("**Preferred time:**", decision["preferred_time"])

    if decision.get("problem"):

        st.write("**Appliance problem:**", decision["problem"])

    if decision.get("landmark"):

        st.write("**Address landmark:**", decision["landmark"])

    if result.get("human_handoff"):

        st.warning(result.get("handoff_reason") or "Human intervention required.")

        st.write("**Category:**", format_status(result.get("handoff_category")))

    for error in result.get("errors", []):

        st.error(str(error))

    if not result.get("scheduling_applied"):

        st.info(
            "This is an individual workflow preview. "
            "Final technician scheduling has not "
            "been applied."
        )

    with st.expander("Structured Decision JSON"):

        st.json(decision)

    with st.expander("Complete API Response"):

        st.json(result)


def render_customer_simulation(client: APIClient):

    render_header(
        "Customer Simulation",
        "Simulate an individual customer conversation "
        "and inspect the resulting AI decision.",
    )

    try:

        response = client.get_tomorrow_visits()

        visits = extract_records(response, "visits", "appointments")

    except APIError as exc:

        render_error(exc)
        return

    except ValueError as exc:

        st.error(str(exc))
        return

    eligible_visits = [
        visit
        for visit in visits
        if visit.get("status") in {"booked", "pending"}
        and not visit.get("do_not_call", False)
    ]

    if not eligible_visits:

        st.warning(
            "No eligible appointments are available " "for individual simulation."
        )

    else:

        visit_map = {}

        for visit in eligible_visits:

            visit_id = visit.get("visit_id", visit.get("id"))

            if visit_id is not None:

                visit_map[visit_id] = visit

        if not visit_map:

            st.error("No valid visit identifiers found.")
            return

        def format_visit(visit_id):

            visit = visit_map[visit_id]

            return (
                f"Visit #{visit_id} — "
                f"{visit.get('customer_name', 'Customer')} "
                f"— {visit.get('appliance', 'Appliance')}"
            )

        selected_id = st.selectbox(
            "Select Customer Appointment",
            options=list(visit_map.keys()),
            format_func=format_visit,
        )

        selected_visit = visit_map[selected_id]

        if st.session_state.get("selected_simulation_visit") != selected_id:
            st.session_state.pop("customer_simulation_result", None)
        st.session_state["selected_simulation_visit"] = selected_id

        col1, col2, col3 = st.columns(3)

        col1.metric("Appliance", selected_visit.get("appliance", "N/A"))

        col2.metric("Status", format_status(selected_visit.get("status")))

        col3.metric("Preferred Time", selected_visit.get("preferred_time") or "N/A")

        st.divider()

        st.subheader("Conversation Inputs")

        st.caption(
            "Enter one response per line. " "Responses are consumed sequentially."
        )

        with st.form(f"customer_simulation_form_{selected_id}"):

            call_input = st.text_area(
                "Calling Agent Responses",
                value="1",
                height=100,
                help=(
                    "1 = Confirm, 2 = Cancel, "
                    "3 = Reschedule. "
                    "Use no_answer for unanswered calls."
                ),
            )

            detail_input = st.text_area(
                "Detail Agent Responses",
                value=(
                    "My appliance is not working properly.\n"
                    "Near Main Market.\n"
                    "9 AM works for me."
                ),
                height=160,
                help=("English, Hindi and Hinglish " "responses are supported."),
            )

            alternative_input = st.text_area(
                "Alternative Slot Responses (Optional)",
                help="Individual previews do not apply scheduling or resolve alternative slots.",
                height=100,
                placeholder=("The first option works for me."),
            )

            acknowledged = st.checkbox(
                "I understand that this simulation "
                "may persist conversation logs and "
                "customer contact preferences."
            )

            submitted = st.form_submit_button(
                "Run Customer Simulation", type="primary", use_container_width=True
            )

        if submitted:

            call_responses = parse_call_responses(call_input)

            detail_responses = parse_responses(detail_input)

            alternative_responses = parse_responses(alternative_input)

            if not acknowledged:

                st.warning("Please acknowledge the simulation " "before proceeding.")

            elif not 1 <= len(call_responses) <= 3:

                st.error("Enter between 1 and 3 " "calling responses.")

            elif len(detail_responses) > 8:

                st.error("Maximum 8 detail responses allowed.")

            elif len(alternative_responses) > 2:

                st.error("Maximum 2 alternative responses allowed.")

            else:

                st.session_state.pop("customer_simulation_result", None)

                try:

                    with st.spinner("Executing customer workflow..."):

                        result = client.run_customer_simulation(
                            visit_id=int(selected_id),
                            call_responses=call_responses,
                            detail_responses=detail_responses,
                            alternative_responses=(alternative_responses),
                        )

                    st.session_state["customer_simulation_result"] = result
                    if result.get("run_id"):
                        st.session_state["last_run_id"] = result["run_id"]

                    invalidate_dashboard()

                except APIError as exc:

                    invalidate_dashboard()
                    render_error(exc)

    if "customer_simulation_result" in st.session_state:

        render_customer_result(st.session_state["customer_simulation_result"])


def check_batch_readiness(client: APIClient):

    expected_ids = set(range(1, 11))

    try:

        response = client.get_tomorrow_visits()

        visits = extract_records(response, "visits", "appointments")

    except (APIError, ValueError) as exc:

        return {
            "ready": False,
            "eligible_count": 0,
            "missing_ids": [],
            "unexpected_ids": [],
            "opted_out_ids": [],
            "error": str(exc),
        }

    eligible_ids = set()

    opted_out_ids = set()

    for visit in visits:

        visit_id = visit.get("visit_id", visit.get("id"))

        if visit_id is None:

            continue

        try:
            visit_id = int(visit_id)
        except (TypeError, ValueError):
            return {
                "ready": False,
                "eligible_count": 0,
                "missing_ids": [],
                "unexpected_ids": [],
                "opted_out_ids": [],
                "error": "Invalid visit identifier returned by backend.",
            }

        if visit.get("do_not_call"):

            opted_out_ids.add(visit_id)

        if visit.get("status") in {"booked", "pending"} and not visit.get(
            "do_not_call", False
        ):

            eligible_ids.add(visit_id)

    missing_ids = expected_ids - eligible_ids

    unexpected_ids = eligible_ids - expected_ids

    blocked_ids = expected_ids & opted_out_ids

    ready = not missing_ids and not unexpected_ids and not blocked_ids

    return {
        "ready": ready,
        "eligible_count": len(eligible_ids),
        "missing_ids": sorted(missing_ids),
        "unexpected_ids": sorted(unexpected_ids),
        "opted_out_ids": sorted(blocked_ids),
        "error": None,
    }


def render_batch_result(result):

    st.divider()

    st.subheader("Batch Execution Results")

    if result.get("success"):

        st.success("Batch simulation completed successfully.")

    else:

        st.error("Batch simulation was unsuccessful.")

    run_id = result.get("run_id", "N/A")

    st.caption(f"Simulation ID: {run_id}")

    render_metrics(
        [
            {"label": "Total Customers", "value": result.get("total_customers", 0)},
            {"label": "Completed", "value": result.get("completed_workflows", 0)},
            {"label": "Failed", "value": result.get("failed_workflows", 0)},
        ]
    )

    batch = result.get("batch_result") or {}

    st.subheader("Appointment Outcomes")

    outcomes = [
        ("Confirmed", "total_confirmed"),
        ("Cancelled", "total_cancelled"),
        ("Rescheduled", "total_rescheduled"),
        ("Pending", "total_pending"),
        ("Opted Out", "total_opted_out"),
        ("Human Handoffs", "total_handoffs"),
        ("Waitlist Allocated", "total_waitlist_allocated"),
    ]

    rows = [{"Outcome": label, "Count": batch.get(key, 0)} for label, key in outcomes]

    st.bar_chart(
        pd.DataFrame(rows), x="Outcome", y="Count", color="#818CF8", horizontal=True
    )

    st.subheader("Customer Decisions")

    decisions = batch.get("decisions", [])

    if decisions:

        decision_rows = []

        for decision in decisions:

            assigned_slot = decision.get("assigned_slot") or {}

            decision_rows.append(
                {
                    "Visit ID": decision.get("visit_id"),
                    "Decision": format_status(decision.get("action")),
                    "Reason": decision.get("reason"),
                    "Assigned Time": assigned_slot.get("start_time", "-"),
                    "Handoff": ("Yes" if decision.get("human_handoff") else "No"),
                }
            )

        st.dataframe(
            pd.DataFrame(decision_rows), hide_index=True, use_container_width=True
        )

    st.subheader("Waiting List Results")

    waiting_results = batch.get("waiting_list_results", [])

    if waiting_results:

        waiting_rows = []

        for item in waiting_results:

            slot = item.get("assigned_slot") or {}

            waiting_rows.append(
                {
                    "Waiting List ID": item.get("waiting_list_id"),
                    "Decision": format_status(item.get("action")),
                    "Technician": slot.get("technician_name", "-"),
                    "Assigned Time": slot.get("start_time", "-"),
                    "Reason": item.get("reason"),
                }
            )

        st.dataframe(
            pd.DataFrame(waiting_rows), hide_index=True, use_container_width=True
        )

    else:

        st.info("No waiting-list results available.")

    for error in result.get("errors", []):

        st.error(str(error))

    with st.expander("Customer Workflow Details"):

        for customer in result.get("customer_results", []):

            st.markdown(
                f"**Visit #{customer.get('visit_id')} — "
                f"{customer.get('scenario', 'Unknown')}**"
            )

            nodes = customer.get("visited_nodes", [])

            st.code(" → ".join(nodes), language=None)

            st.divider()

    with st.expander("Complete Simulation JSON"):

        st.json(result)


def render_batch_simulation(client: APIClient):

    render_header(
        "Batch Simulation",
        "Execute the complete appointment management "
        "workflow for all original customers.",
    )

    st.subheader("Simulation Configuration")

    render_metrics(
        [
            {"label": "Original Customers", "value": 10},
            {"label": "Technicians", "value": 3},
            {"label": "Waiting List", "value": 4},
        ]
    )

    st.caption("Default mock scenario configuration.")

    st.divider()

    st.subheader("Simulation Readiness")

    st.button("Refresh Readiness", icon=":material/refresh:")

    with st.spinner("Checking appointment eligibility..."):

        readiness = check_batch_readiness(client)

    if readiness["ready"]:

        st.success(
            "All 10 expected visit IDs are eligible "
            "according to the appointment API."
        )

    else:

        st.warning(
            "The current dataset is not ready " "for the default batch simulation."
        )

        st.metric("Eligible Visits", f"{readiness['eligible_count']}/10")

        if readiness["error"]:

            st.error(readiness["error"])

        if readiness["missing_ids"]:

            st.write("**Missing or processed visits:**", readiness["missing_ids"])

        if readiness["unexpected_ids"]:

            st.write("**Unexpected visit IDs:**", readiness["unexpected_ids"])

        if readiness["opted_out_ids"]:

            st.write("**Opted-out customers' visit IDs:**", readiness["opted_out_ids"])

        with st.expander("How to prepare the mock dataset"):

            st.warning(
                "Resetting the database removes existing "
                "PostgreSQL appointment records. Preserve "
                "your test evidence before proceeding."
            )

            st.code("python -m scripts.seed_database --reset", language="bash")

            st.write("After seeding the mock database, " "click Refresh Readiness.")

    st.divider()

    with st.expander("Execution Stages"):

        st.markdown("""
            1. Customer confirmation calls
            2. Repair detail collection
            3. Structured LLM extraction
            4. FAQ retrieval and escalation
            5. Appointment decisions
            6. Waiting-list allocation
            7. Final schedule generation
            """)

    st.warning(
        "Batch execution modifies appointment records " "and technician allocations."
    )

    st.caption(
        "Execution may take several minutes because " "of external LLM rate limiting."
    )

    acknowledged = st.checkbox(
        "I understand that this simulation " "modifies the mock database.",
        key="batch_execution_acknowledged",
    )

    if st.button(
        "Run Batch Simulation",
        type="primary",
        disabled=(not acknowledged or not readiness["ready"]),
        use_container_width=True,
    ):

        st.session_state.pop("batch_simulation_result", None)

        st.session_state.pop("batch_simulation_error", None)

        try:

            with st.spinner(
                "Executing all customer workflows. " "Please do not refresh the page..."
            ):

                result = client.run_batch_simulation()

            st.session_state["batch_simulation_result"] = result

            st.session_state["last_run_id"] = result.get("run_id")

            invalidate_dashboard()

            st.rerun()

        except APIError as exc:

            st.session_state["batch_simulation_error"] = {
                "message": str(exc),
                "status_code": exc.status_code,
                "details": exc.details,
            }

            invalidate_dashboard()

            st.rerun()

    stored_error = st.session_state.get("batch_simulation_error")

    if stored_error:

        render_error(
            APIError(
                message=stored_error["message"],
                status_code=stored_error["status_code"],
                details=stored_error["details"],
            )
        )

        if st.button("Dismiss Error"):

            st.session_state.pop("batch_simulation_error", None)

            st.rerun()

    if "batch_simulation_result" in st.session_state:

        render_batch_result(st.session_state["batch_simulation_result"])
