import json

import pandas as pd
import streamlit as st

from frontend.api_client import APIClient, APIError

from frontend.components.common import (
    render_header,
    render_error,
    render_metrics,
    extract_records,
)


def format_label(value):

    return str(value or "unknown").replace("_", " ").title()


def render_handoff_card(handoff):

    priority = handoff.get("priority", "normal")

    with st.container(border=True):

        left, right = st.columns([3, 1])

        with left:

            st.subheader(format_label(handoff.get("category")))

            st.caption(
                f"Visit #{handoff.get('visit_id', 'N/A')} | "
                f"Customer #{handoff.get('customer_id', 'N/A')}"
            )

        with right:

            if priority == "high":

                st.error("HIGH PRIORITY")

            else:

                st.info("NORMAL PRIORITY")

        st.write(handoff.get("reason", "No reason recorded."))

        st.caption(f"Status: " f"{format_label(handoff.get('status'))}")

        st.caption(f"Run ID: {handoff.get('run_id', 'N/A')}")

        st.caption(f"Created: {handoff.get('created_at', 'N/A')}")

        with st.expander("Complete Handoff Record"):

            st.json(handoff)


def render_handoff_queue(client):

    st.subheader("Pending Human Handoffs")

    try:

        response = client.get_handoffs()

        handoffs = extract_records(response, "handoffs", "human_handoffs")

    except APIError as exc:

        render_error(exc)
        return

    except ValueError as exc:

        st.error(str(exc))
        return

    high_priority = sum(item.get("priority") == "high" for item in handoffs)

    render_metrics(
        [
            {"label": "Pending Handoffs", "value": len(handoffs)},
            {"label": "High Priority", "value": high_priority},
            {"label": "Normal Priority", "value": len(handoffs) - high_priority},
        ]
    )

    if not handoffs:

        st.success("No pending human handoffs.")
        return

    priority_filter = st.selectbox("Filter by Priority", ["All", "High", "Normal"])

    run_ids = sorted({item["run_id"] for item in handoffs if item.get("run_id")})

    run_filter = st.selectbox("Filter by Simulation", ["All Runs"] + run_ids)

    filtered = handoffs

    if priority_filter != "All":

        filtered = [
            item for item in filtered if item.get("priority") == priority_filter.lower()
        ]

    if run_filter != "All Runs":

        filtered = [item for item in filtered if item.get("run_id") == run_filter]

    filtered = sorted(filtered, key=lambda item: item.get("priority") != "high")

    st.caption(f"Showing {len(filtered)} of " f"{len(handoffs)} handoffs.")

    for handoff in filtered:

        render_handoff_card(handoff)

    if not filtered:

        st.info("No handoffs match the selected filters.")

    st.caption(
        "This queue is read-only. Human resolution "
        "must be handled outside the simulation dashboard."
    )


def render_transcripts(transcripts):

    st.subheader("Conversation Transcripts")

    if not transcripts:

        st.info("No transcripts found.")
        return

    agent_filter = st.selectbox(
        "Agent", ["All Agents", "Calling Agent", "Detail Agent"]
    )

    visit_ids = sorted(
        {item["visit_id"] for item in transcripts if item.get("visit_id") is not None}
    )

    visit_filter = st.selectbox("Customer Visit", ["All Visits"] + visit_ids)

    filtered = transcripts

    if agent_filter != "All Agents":

        selected_agent = agent_filter.lower().replace(" ", "_")

        filtered = [item for item in filtered if item.get("agent") == selected_agent]

    if visit_filter != "All Visits":

        filtered = [item for item in filtered if item.get("visit_id") == visit_filter]

    st.caption(f"{len(filtered)} matching transcript(s)")

    for index, transcript in enumerate(filtered):

        agent = format_label(transcript.get("agent"))

        visit_id = transcript.get("visit_id")

        with st.expander(f"Visit #{visit_id} — {agent}", expanded=(index == 0)):

            st.caption(f"Language: " f"{format_label(transcript.get('language'))}")

            st.caption(
                f"Call status: " f"{format_label(transcript.get('call_status'))}"
            )

            for message in transcript.get("messages", []):

                role = message.get("role", "system")

                content = message.get("content", "")

                if role == "customer":

                    with st.chat_message("user", avatar="👤"):

                        st.write(content)

                elif role == "agent":

                    with st.chat_message("assistant", avatar="🎙️"):

                        st.write(content)

                else:

                    st.caption(f"System: {content}")

                if message.get("timestamp"):

                    st.caption(message["timestamp"])

    if not filtered:

        st.info("No transcripts match the selected filters.")


def render_extracted_details(records):

    st.subheader("Structured LLM Extraction")

    if not records:

        st.info("No extracted details found.")
        return

    for record in records:

        extracted = record.get("extracted_json") or {}

        visit_id = record.get("visit_id")

        with st.expander(f"Visit #{visit_id} — Extracted Repair Details"):

            col1, col2 = st.columns(2)

            with col1:

                st.write("**Appliance:**", extracted.get("appliance") or "N/A")

                st.write("**Problem:**", extracted.get("problem") or "N/A")

                st.write("**Landmark:**", extracted.get("landmark") or "N/A")

            with col2:

                st.write(
                    "**Preferred Time:**", extracted.get("preferred_time") or "N/A"
                )

                st.write("**Intent:**", format_label(extracted.get("intent")))

                st.write("**Language:**", format_label(extracted.get("language")))

            if record.get("urgent") or extracted.get("urgent"):

                st.error(
                    extracted.get("urgency_reason") or "Urgent safety concern detected."
                )

            if record.get("needs_clarification"):

                st.warning("Additional customer clarification required.")

            if extracted.get("ambiguous_time"):

                st.warning("Preferred appointment time is ambiguous.")

            if extracted.get("faq_question"):

                st.info(f"FAQ: {extracted['faq_question']}")

            st.caption(f"Model: {record.get('model', 'N/A')}")

            st.markdown("**Extracted JSON**")

            st.json(extracted)

            if record.get("raw_input"):

                st.markdown("**Raw Customer Input**")

                st.write(record["raw_input"])


def render_decision_logs(decisions):

    st.subheader("Decision Agent Logs")

    if not decisions:

        st.info("No decision logs found.")
        return

    rows = []

    for decision in decisions:

        rows.append(
            {
                "Visit ID": decision.get("visit_id"),
                "Decision": format_label(decision.get("decision")),
                "Reason": decision.get("reason"),
                "Priority": format_label(decision.get("priority")),
                "Human Handoff": ("Yes" if decision.get("human_handoff") else "No"),
            }
        )

    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

    st.divider()

    st.markdown("**Detailed Decision Records**")

    for decision in decisions:

        visit_id = decision.get("visit_id")

        action = format_label(decision.get("decision"))

        with st.expander(f"Visit #{visit_id} — {action}"):

            st.write("**Reason:**", decision.get("reason", "N/A"))

            metadata = decision.get("metadata") or {}

            original = metadata.get("original_slot")

            assigned = metadata.get("assigned_slot")

            released = metadata.get("released_slot")

            for label, slot in [
                ("Original Slot", original),
                ("Assigned Slot", assigned),
                ("Released Slot", released),
            ]:

                if isinstance(slot, dict):

                    st.markdown(f"**{label}**")

                    st.write(
                        f"{slot.get('technician_name', 'N/A')} | "
                        f"{slot.get('start_time', 'N/A')} | "
                        f"{slot.get('slot_date', 'N/A')}"
                    )

            if decision.get("human_handoff"):

                st.warning("Human intervention required.")

            st.json(decision)


def render_waiting_list_logs(records):

    st.subheader("Waiting-list Allocation Logs")

    if not records:

        st.info("No waiting-list logs found.")
        return

    rows = []

    for record in records:

        rows.append(
            {
                "Waiting List ID": record.get("waiting_list_id"),
                "Customer ID": record.get("customer_id"),
                "Visit ID": record.get("visit_id"),
                "Decision": format_label(record.get("decision")),
                "Customer Response": record.get("raw_response"),
                "Reason": record.get("reason"),
            }
        )

    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

    for record in records:

        waiting_id = record.get("waiting_list_id")

        with st.expander(f"Waiting List #{waiting_id}"):

            st.json(record)


def render_run_handoffs(handoffs):

    st.subheader("Simulation-specific Handoffs")

    if not handoffs:

        st.success("No human handoffs recorded for this run.")

        return

    ordered = sorted(handoffs, key=lambda item: item.get("priority") != "high")

    for handoff in ordered:

        render_handoff_card(handoff)


def render_audit_export(logs, run_id):

    st.divider()

    st.subheader("Export Audit Report")

    json_data = json.dumps(logs, indent=2, ensure_ascii=False, default=str)

    st.download_button(
        "Download Complete Audit Report (JSON)",
        data=json_data.encode("utf-8"),
        file_name=f"audit_{run_id}.json",
        mime="application/json",
        use_container_width=True,
    )


def render_audit_logs(client):

    st.subheader("Simulation Audit Trail")

    default_run_id = (
        st.session_state.get("last_run_id")
        or st.session_state.get("audit_run_id")
        or ""
    )

    with st.form("audit_search_form"):

        run_id = st.text_input(
            "Simulation Run ID", value=default_run_id, placeholder="SIM-XXXXXXXXXXXX"
        )

        submitted = st.form_submit_button(
            "Load Audit Logs", type="primary", use_container_width=True
        )

    if submitted:

        st.session_state.pop("audit_logs", None)

        if not run_id.strip():

            st.warning("Enter a valid simulation run ID.")

        else:

            try:

                with st.spinner("Retrieving audit logs..."):

                    logs = client.get_logs(run_id.strip())

                if not isinstance(logs, dict):

                    st.error("Unexpected audit response.")
                    return

                if isinstance(logs.get("data"), dict):

                    logs = logs["data"]

                st.session_state["audit_logs"] = logs

                st.session_state["audit_run_id"] = run_id.strip()

            except APIError as exc:

                render_error(exc)

    logs = st.session_state.get("audit_logs")

    if logs is None:

        st.info(
            "Enter a simulation run ID to inspect " "its complete execution history."
        )

        return

    loaded_run_id = st.session_state.get("audit_run_id", "unknown")

    st.success(f"Audit records loaded for {loaded_run_id}")

    transcripts = logs.get("transcripts", [])

    extracted = logs.get("extracted_details", [])

    decisions = logs.get("decisions", [])

    waiting = logs.get("waiting_list_logs", [])

    handoffs = logs.get("human_handoffs", [])

    render_metrics(
        [
            {"label": "Transcripts", "value": len(transcripts)},
            {"label": "Extractions", "value": len(extracted)},
            {"label": "Decisions", "value": len(decisions)},
            {"label": "Waitlist Logs", "value": len(waiting)},
            {"label": "Handoffs", "value": len(handoffs)},
        ]
    )

    tabs = st.tabs(
        ["Conversations", "Extracted JSON", "Decisions", "Waiting List", "Handoffs"]
    )

    with tabs[0]:

        render_transcripts(transcripts)

    with tabs[1]:

        render_extracted_details(extracted)

    with tabs[2]:

        render_decision_logs(decisions)

    with tabs[3]:

        render_waiting_list_logs(waiting)

    with tabs[4]:

        render_run_handoffs(handoffs)

    render_audit_export(logs, loaded_run_id)


def render(client: APIClient):

    render_header(
        "Audit & Human Handoffs",
        "Inspect customer conversations, structured "
        "extractions, decision reasoning and escalations.",
    )

    section = st.radio(
        "Audit Section",
        ["Simulation Audit Trail", "Human Handoff Queue"],
        horizontal=True,
    )

    st.divider()

    if section == "Simulation Audit Trail":

        render_audit_logs(client)

    else:

        render_handoff_queue(client)
