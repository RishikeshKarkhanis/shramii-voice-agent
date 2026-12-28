import pytest

from langsmith import tracing_context


@pytest.fixture(autouse=True)
def disable_langsmith_tracing():

    with tracing_context(enabled=False):

        yield
