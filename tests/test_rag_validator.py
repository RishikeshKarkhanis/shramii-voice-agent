import pytest

from app.services.rag_validator import RAGValidator

from app.schemas.rag import GeneratedAnswer, RetrievedSource


@pytest.fixture
def sources():

    return [
        RetrievedSource(
            chunk_id="KB-001",
            source="pricing.md",
            section="AC Servicing",
            content="Standard AC servicing costs INR 599.",
            distance=0.1,
        )
    ]


@pytest.mark.parametrize(
    "answer",
    [
        "AC servicing costs ₹599.",
        "AC servicing costs INR 599.",
        "AC servicing costs Rs. 599.",
        "AC servicing costs 599 rupees.",
        "AC servicing ka charge 599 rupaye hai.",
    ],
)
def test_supported_prices(answer, sources):

    assert RAGValidator.validate_prices(answer, sources)


@pytest.mark.parametrize(
    "answer",
    [
        "AC servicing costs ₹799.",
        "AC servicing costs INR 999.",
        "AC servicing costs Rs. 1,500.",
        "AC servicing costs ₹599 plus ₹200.",
    ],
)
def test_unsupported_prices(answer, sources):

    assert not RAGValidator.validate_prices(answer, sources)


def test_unknown_answer(sources):

    answer = GeneratedAnswer(
        answer="Information unavailable",
        answer_found=False,
        reason="Not in knowledge base",
    )

    valid, reason = RAGValidator.validate(answer, sources)

    assert valid is False


def test_empty_sources():

    answer = GeneratedAnswer(
        answer="AC servicing costs ₹599.", answer_found=True, reason="Price available"
    )

    valid, reason = RAGValidator.validate(answer, [])

    assert valid is False


def test_empty_answer(sources):

    answer = GeneratedAnswer(answer="", answer_found=True, reason="Price available")

    valid, reason = RAGValidator.validate(answer, sources)

    assert valid is False


def test_contradictory_answer_classification():

    sources = [
        RetrievedSource(
            chunk_id="KB-002",
            source="pricing.md",
            section="Spare Part Replacement",
            content=("Exact replacement prices are not available."),
            distance=0.1,
        )
    ]

    answer = GeneratedAnswer(
        answer=(
            "The exact replacement cost is not available. "
            "A technician must inspect the appliance."
        ),
        answer_found=True,
        source_ids=["KB-002"],
        reason="Relevant document found",
    )

    valid, reason = RAGValidator.validate(answer, sources)

    assert valid is False

    assert reason == ("Generated answer indicates unavailable information")
