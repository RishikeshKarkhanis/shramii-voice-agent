from collections import Counter
from datetime import datetime

import pandas as pd
import streamlit as st


from frontend.api_client import APIClient, APIError

from frontend.components.common import (
    render_header,
    render_error,
    render_metrics,
    extract_records,
)

STATUS_LABELS = {
    "booked": "Booked",
    "confirmed": "Confirmed",
    "cancelled": "Cancelled",
    "rescheduled": "Rescheduled",
    "pending": "Pending",
    "human_handoff": "Human Handoff",
}


@st.cache_data(ttl=30, show_spinner=False)
def fetch_dashboard_data(base_url: str):

    client = APIClient(base_url)

    visits_response = client.get_tomorrow_visits()

    schedule_response = client.get_schedule()

    handoffs_response = client.get_handoffs()

    visits = extract_records(visits_response, "visits", "appointments")

    handoffs = extract_records(handoffs_response, "handoffs", "human_handoffs")

    schedule = schedule_response

    if isinstance(schedule.get("data"), dict):

        schedule = schedule["data"]

    return {
        "visits": visits,
        "schedule": schedule,
        "handoffs": handoffs,
        "updated_at": datetime.now().strftime("%d %b %Y, %I:%M:%S %p"),
    }


def render_summary(visits, schedule, handoffs):

    high_priority = sum(1 for handoff in handoffs if handoff.get("priority") == "high")

    render_metrics(
        [
            {"label": "Total Visits", "value": len(visits)},
            {
                "label": "Active Appointments",
                "value": schedule.get("total_appointments", 0),
            },
            {
                "label": "Scheduled Technicians",
                "value": schedule.get("total_technicians", 0),
            },
            {"label": "Pending Handoffs", "value": len(handoffs)},
        ]
    )

    if high_priority:

        st.warning(
            f"{high_priority} high-priority " "handoff(s) require human attention."
        )


def render_appointment_distribution(visits):

    st.subheader("Appointment Status")

    if not visits:

        st.info("No appointment records available.")
        return

    counts = Counter(visit.get("status", "unknown") for visit in visits)

    rows = [
        {
            "Status": STATUS_LABELS.get(status, status.replace("_", " ").title()),
            "Appointments": count,
        }
        for status, count in counts.items()
    ]

    dataframe = pd.DataFrame(rows)

    st.bar_chart(
        dataframe, x="Status", y="Appointments", color="#818CF8", horizontal=True
    )


def render_technician_workload(schedule):

    st.subheader("Technician Workload")

    technicians = schedule.get("technicians", [])

    if not technicians:

        st.info("No technician allocations available.")
        return

    rows = []

    for technician in technicians:

        appointments = technician.get("appointments", [])

        rows.append(
            {
                "Technician": technician.get("technician_name", "Unknown"),
                "Appointments": len(appointments),
            }
        )

    dataframe = pd.DataFrame(rows)

    st.bar_chart(
        dataframe, x="Technician", y="Appointments", color="#34D399", horizontal=True
    )


def render_recent_handoffs(handoffs):

    st.subheader("Human Handoff Queue")

    if not handoffs:

        st.success("No pending human handoffs.")
        return

    ordered_handoffs = sorted(
        handoffs, key=lambda item: (item.get("priority") != "high")
    )

    rows = []

    for handoff in ordered_handoffs[:5]:

        rows.append(
            {
                "Visit ID": handoff.get("visit_id"),
                "Category": handoff.get("category", "unknown")
                .replace("_", " ")
                .title(),
                "Priority": handoff.get("priority", "normal").upper(),
                "Reason": handoff.get("reason", ""),
                "Status": handoff.get("status", "pending").title(),
            }
        )

    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True)

    st.caption(f"Showing {len(rows)} of " f"{len(handoffs)} pending handoffs.")


def render_system_information(client):

    with st.expander("System Information"):

        st.write("**Backend:** FastAPI")

        st.write("**Orchestration:** LangGraph")

        st.write("**LLM Framework:** LangChain")

        st.write("**Databases:** PostgreSQL and MongoDB")

        st.write("**Observability:** LangSmith")

        if st.button("Check External Services"):

            try:

                with st.spinner("Checking external services..."):

                    response = client.get_service_health()

                st.success("Service health request successful.")

                st.json(response)

            except APIError as exc:

                render_error(exc)


def render(client: APIClient):

    render_header(
        "Overview",
        "Monitor appointments, technician workloads " "and customer escalations.",
    )

    if st.button("Refresh Dashboard", icon=":material/refresh:"):

        fetch_dashboard_data.clear()

    try:

        with st.spinner("Loading dashboard..."):

            data = fetch_dashboard_data(client.base_url)

    except APIError as exc:

        render_error(exc)
        return

    except (ValueError, TypeError, AttributeError) as exc:

        st.error(f"Unable to process dashboard data: {exc}")
        return

    visits = data["visits"]
    schedule = data["schedule"]
    handoffs = data["handoffs"]

    col1, col2 = st.columns(2)

    with col1:

        st.caption(f"Schedule date: " f"{schedule.get('schedule_date', 'N/A')}")

    with col2:

        st.caption(f"Last updated: {data['updated_at']}")

    render_summary(visits, schedule, handoffs)

    st.divider()

    left, right = st.columns(2)

    with left:

        render_appointment_distribution(visits)

    with right:

        render_technician_workload(schedule)

    st.divider()

    render_recent_handoffs(handoffs)

    st.divider()

    render_system_information(client)
