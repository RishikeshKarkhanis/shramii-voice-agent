import sys

from pathlib import Path

import streamlit as st

ROOT_DIR = Path(__file__).resolve().parents[1]

if str(ROOT_DIR) not in sys.path:

    sys.path.insert(0, str(ROOT_DIR))


from frontend.api_client import APIClient, APIError
from frontend.config import APP_NAME, APP_VERSION
from frontend.views import overview, simulation, schedule, audit

st.set_page_config(
    page_title=APP_NAME, page_icon="🎙️", layout="wide", initial_sidebar_state="expanded"
)


client = APIClient()


def render_sidebar():

    with st.sidebar:

        st.title("🎙️ Shramii")

        st.caption("Voice AI Agent")

        st.divider()

        page = st.radio(
            "Navigation",
            [
                "Overview",
                "Customer Simulation",
                "Batch Simulation",
                "Technician Schedule",
                "Audit & Handoffs",
            ],
        )

        st.divider()

        st.caption("Backend Connectivity")

        try:

            client.get_health()

            st.success("Backend connected")

        except APIError as exc:

            st.error(str(exc))

        st.divider()

        st.caption("Powered by")

        st.markdown("LangChain · LangGraph · Gemini")

        st.caption(f"Version {APP_VERSION}")

        return page


def main():

    page = render_sidebar()

    if page == "Overview":

        overview.render(client)

    elif page == "Customer Simulation":

        simulation.render_customer_simulation(client)

    elif page == "Batch Simulation":

        simulation.render_batch_simulation(client)

    elif page == "Technician Schedule":

        schedule.render(client)

    elif page == "Audit & Handoffs":

        audit.render(client)


if __name__ == "__main__":

    main()
