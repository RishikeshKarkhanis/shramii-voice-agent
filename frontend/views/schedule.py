from collections import Counter

import pandas as pd
import streamlit as st

from frontend.api_client import APIClient, APIError
from frontend.components.common import (
    render_header,
    render_error,
    render_metrics,
)

STATUS_COLORS = {
    "booked": "#60A5FA",
    "confirmed": "#34D399",
    "rescheduled": "#A78BFA",
    "pending": "#FBBF24",
    "human_handoff": "#F87171",
}


def format_status(status):
    return str(status or "unknown").replace("_", " ").title()


def normalize_time(value):
    if not value:
        return "-"

    return str(value)[:5]


def flatten_schedule(schedule):
    rows = []

    for technician in schedule.get("technicians", []):
        for appointment in technician.get("appointments", []):
            rows.append(
                {
                    "Technician ID": technician.get("technician_id"),
                    "Technician": technician.get("technician_name", "Unknown"),
                    "Specialization": technician.get("specialization", "-"),
                    "Visit ID": appointment.get("visit_id"),
                    "Customer": appointment.get("customer_name", "-"),
                    "Appliance": appointment.get("appliance", "-"),
                    "Problem": appointment.get("problem") or "-",
                    "Start Time": normalize_time(appointment.get("start_time")),
                    "End Time": normalize_time(appointment.get("end_time")),
                    "Status": format_status(
                        appointment.get("visit_status") or appointment.get("status")
                    ),
                    "Address": appointment.get("address") or "-",
                    "Landmark": appointment.get("landmark") or "-",
                    "Reason": appointment.get("reason") or "-",
                }
            )

    return rows


def render_schedule_summary(schedule, rows):
    status_counts = Counter(row["Status"] for row in rows)

    render_metrics(
        [
            {
                "label": "Active Appointments",
                "value": len(rows),
            },
            {
                "label": "Technicians",
                "value": schedule.get("total_technicians", 0),
            },
            {
                "label": "Confirmed",
                "value": status_counts["Confirmed"],
            },
            {
                "label": "Rescheduled",
                "value": status_counts["Rescheduled"],
            },
        ]
    )


def render_integrity_checks(rows):
    st.subheader("Schedule Integrity")

    slot_keys = [(row["Technician ID"], row["Start Time"]) for row in rows]

    visit_ids = [row["Visit ID"] for row in rows]

    complete_identifiers = all(
        row["Technician ID"] is not None
        and row["Visit ID"] is not None
        and row["Start Time"] != "-"
        for row in rows
    )

    if not rows or not complete_identifiers:
        st.warning("Insufficient schedule data to verify integrity.")
        return

    no_double_booking = len(slot_keys) == len(set(slot_keys))

    no_duplicate_visits = len(visit_ids) == len(set(visit_ids))

    no_cancelled_visits = all(row["Status"] != "Cancelled" for row in rows)

    checks = [
        ("No technician double bookings", no_double_booking),
        ("No duplicate visit allocations", no_duplicate_visits),
        ("No cancelled appointments allocated", no_cancelled_visits),
    ]

    columns = st.columns(3)

    for column, (label, passed) in zip(columns, checks):
        with column:
            if passed:
                st.success(label)
            else:
                st.error(label)

    st.caption(
        "Integrity checks are based on the returned "
        "active schedule. Database constraints remain "
        "the authoritative protection."
    )


def render_timetable(schedule, rows):
    st.subheader("Technician Timetable")

    technicians = schedule.get("technicians", [])

    if not technicians:
        st.info("No technician schedule available.")
        return

    technician_names = [
        technician.get("technician_name", "Unknown") for technician in technicians
    ]

    working_hours = [f"{hour:02d}:00" for hour in range(9, 18)]

    lookup = {}

    for row in rows:
        key = (row["Technician"], row["Start Time"])
        lookup.setdefault(key, []).append(row)

    timetable = []

    for hour in working_hours:
        entry = {"Time": hour}

        for technician in technician_names:
            appointments = lookup.get((technician, hour), [])

            if appointments:
                entry[technician] = "\n".join(
                    f"{item['Customer']} | "
                    f"{item['Appliance']} | "
                    f"{item['Status']}"
                    for item in appointments
                )
            else:
                entry[technician] = "—"

        timetable.append(entry)

    dataframe = pd.DataFrame(timetable)

    def highlight_cell(value):
        if value == "—":
            return "background-color: #151E2E;" "color: #64748B;"

        status = value.split(" | ")[-1].strip()

        color = STATUS_COLORS.get(
            status.lower().replace(" ", "_"),
            "#94A3B8",
        )

        return f"color: {color};" "font-weight: 600;" "background-color: #1E293B;"

    styled = dataframe.style.map(
        highlight_cell,
        subset=technician_names,
    )

    st.dataframe(
        styled,
        hide_index=True,
        use_container_width=True,
        height=360,
    )

    st.caption(
        "A dash indicates no active appointment. "
        "It does not guarantee that the technician "
        "is available for booking."
    )


def render_technician_details(schedule, rows):
    st.subheader("Technician-wise Appointments")

    technicians = schedule.get("technicians", [])

    if not technicians:
        st.info("No technician records available.")
        return

    tabs = st.tabs(
        [technician.get("technician_name", "Unknown") for technician in technicians]
    )

    for tab, technician in zip(tabs, technicians):
        with tab:
            technician_id = technician.get("technician_id")

            technician_rows = [
                row for row in rows if row["Technician ID"] == technician_id
            ]

            technician_rows.sort(key=lambda row: row["Start Time"])

            st.markdown(f"### {technician.get('technician_name')}")

            st.caption(f"Specialization: " f"{technician.get('specialization', '-')}")

            st.metric(
                "Assigned Appointments",
                len(technician_rows),
            )

            if not technician_rows:
                st.info("No assigned appointments.")
                continue

            for appointment in technician_rows:
                with st.container(border=True):
                    left, right = st.columns([1, 3])

                    with left:
                        st.subheader(appointment["Start Time"])

                        st.caption(f"Until {appointment['End Time']}")

                        st.caption(f"Visit #{appointment['Visit ID']}")

                    with right:
                        st.markdown(f"**{appointment['Customer']}**")

                        st.write(
                            f"{appointment['Appliance']} — " f"{appointment['Problem']}"
                        )

                        st.write(f"**Status:** {appointment['Status']}")

                        st.caption(f"Address: {appointment['Address']}")

                        st.caption(f"Landmark: {appointment['Landmark']}")

                    with st.expander("Scheduling Reason"):
                        st.write(appointment["Reason"])


def render_export(rows, schedule_date):
    st.subheader("Export Schedule")

    if not rows:
        st.info("No appointments available for export.")
        return

    dataframe = pd.DataFrame(rows)

    csv_data = dataframe.to_csv(index=False).encode("utf-8")

    st.download_button(
        label="Download Technician Schedule (CSV)",
        data=csv_data,
        file_name=f"shramii_schedule_{schedule_date}.csv",
        mime="text/csv",
        use_container_width=True,
    )

    with st.expander("Complete Schedule Table"):
        st.dataframe(
            dataframe,
            hide_index=True,
            use_container_width=True,
        )


def render(client: APIClient):
    render_header(
        "Technician Schedule",
        "View final appointment allocations, "
        "technician workloads and scheduling integrity.",
    )

    st.button(
        "Refresh Schedule",
        icon=":material/refresh:",
    )

    try:
        with st.spinner("Loading technician schedule..."):
            schedule = client.get_schedule()

    except APIError as exc:
        render_error(exc)
        return

    if not isinstance(schedule, dict):
        st.error("Unexpected schedule response.")
        return

    if isinstance(schedule.get("data"), dict):
        schedule = schedule["data"]

    schedule_date = schedule.get("schedule_date", "unknown")

    st.caption(f"Appointment date: {schedule_date}")

    rows = flatten_schedule(schedule)

    if not rows:
        st.warning("No active appointments found for tomorrow.")
        return

    render_schedule_summary(schedule, rows)

    st.divider()

    render_integrity_checks(rows)

    st.divider()

    render_timetable(schedule, rows)

    st.divider()

    render_technician_details(schedule, rows)

    st.divider()

    render_export(rows, schedule_date)
