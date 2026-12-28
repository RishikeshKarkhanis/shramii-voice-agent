import re

from decimal import Decimal

from app.schemas.rag import GeneratedAnswer, RetrievedSource


class RAGValidator:

    PRICE_PATTERN = re.compile(
        r"(?:₹|INR|Rs\.?)\s*(\d[\d,]*(?:\.\d+)?)"
        r"|(\d[\d,]*(?:\.\d+)?)\s*"
        r"(?:rupees|rupaye|रुपये|रुपए|INR|Rs\.?)",
        re.IGNORECASE,
    )

    UNAVAILABLE_PATTERNS = (
        r"\b(?:not available|unavailable)\b",
        r"\bnot (?:provided|specified|listed|known)\b",
        r"\b(?:cannot|can't) (?:provide|determine|confirm)\b",
        r"\b(?:inspection|diagnosis) is required\b",
        r"\bbefore providing (?:a|an) (?:repair )?estimate\b",
        r"\b(?:nahi|nahin) (?:pata|hai|mil)\b",
        r"उपलब्ध नहीं",
        r"जानकारी नहीं",
    )

    # ======================================
    # EXTRACT MONETARY AMOUNTS
    # ======================================

    @classmethod
    def extract_prices(cls, text: str) -> set[Decimal]:

        prices = set()

        for match in cls.PRICE_PATTERN.finditer(text):

            value = match.group(1) or match.group(2)

            prices.add(Decimal(value.replace(",", "")))

        return prices

    # ======================================
    # VALIDATE MONETARY CLAIMS
    # ======================================

    @classmethod
    def validate_prices(cls, answer: str, sources: list[RetrievedSource]) -> bool:

        answer_prices = cls.extract_prices(answer)

        supported_prices = set()

        for source in sources:

            supported_prices.update(cls.extract_prices(source.content))

        return answer_prices.issubset(supported_prices)

    # ======================================
    # DETECT UNAVAILABLE INFORMATION
    # ======================================

    @classmethod
    def indicates_unavailable_information(cls, answer: str) -> bool:

        return any(
            re.search(pattern, answer, re.IGNORECASE)
            for pattern in cls.UNAVAILABLE_PATTERNS
        )

    # ======================================
    # COMPLETE ANSWER VALIDATION
    # ======================================

    @classmethod
    def validate(
        cls, answer: GeneratedAnswer, sources: list[RetrievedSource]
    ) -> tuple[bool, str]:

        if not answer.answer_found:

            return False, "Requested information unavailable"

        if not answer.answer.strip():

            return False, "Generated answer is empty"

        if not sources:

            return False, "No supporting sources"

        if cls.indicates_unavailable_information(answer.answer):

            return False, ("Generated answer indicates unavailable information")

        if not cls.validate_prices(answer.answer, sources):

            return False, "Unsupported monetary claim"

        return True, "Basic answer validation passed"
