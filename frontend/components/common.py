import streamlit as st

from frontend.api_client import APIError


def render_header(title: str, description: str):

    st.title(title)
    st.caption(description)
    st.divider()


def render_error(error: APIError):

    st.error(str(error))

    if error.status_code:

        st.caption(f"HTTP Status: {error.status_code}")

    if error.details:

        with st.expander("Technical details"):

            st.json(error.details)


def render_metrics(metrics: list):

    columns = st.columns(len(metrics))

    for column, metric in zip(columns, metrics):

        with column:

            st.metric(
                label=metric["label"],
                value=metric["value"],
                delta=metric.get("delta"),
                border=True,
            )


def extract_records(response, *possible_keys):

    if isinstance(response, list):

        return response

    if isinstance(response, dict):

        for key in possible_keys:

            value = response.get(key)

            if isinstance(value, list):

                return value

        if isinstance(response.get("data"), dict):

            return extract_records(response["data"], *possible_keys)

        if isinstance(response.get("data"), list):

            return response["data"]

    raise ValueError("Unexpected backend response structure.")
