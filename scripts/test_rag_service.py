from uuid import uuid4

from app.services.rag_service import RAGService

from app.schemas.rag import RAGInput


def main():

    service = RAGService()

    cases = [
        {
            "question": "How much does AC servicing cost?",
            "language": "english",
            "expected": True,
        },
        {
            "question": "AC servicing ka kitna charge hai?",
            "language": "hinglish",
            "expected": True,
        },
        {
            "question": "What are your working hours?",
            "language": "english",
            "expected": True,
        },
        {
            "question": "How much does refrigerator inspection cost?",
            "language": "english",
            "expected": True,
        },
        {
            "question": "How can I cancel my appointment?",
            "language": "english",
            "expected": True,
        },
        {
            "question": "Exactly how much will it cost to replace my microwave control board?",
            "language": "english",
            "expected": False,
        },
        {
            "question": "Do you repair laptops?",
            "language": "english",
            "expected": False,
        },
        {
            "question": "Is the technician available tomorrow at 2 PM?",
            "language": "english",
            "expected": False,
        },
    ]

    passed = 0

    for case in cases:

        print("\n" + "=" * 60)

        print("QUESTION:", case["question"])

        request = RAGInput(
            run_id=f"RAG-TEST-{uuid4()}",
            visit_id=1,
            customer_id=1,
            question=case["question"],
            language=case["language"],
        )

        result = service.answer(request)

        print("\nANSWER:", result.answer)

        print("ANSWER FOUND:", result.answer_found)

        print("HUMAN HANDOFF:", result.human_handoff)

        print("REASON:", result.reason)

        print("\nRETRIEVED SOURCES:")

        for source in result.retrieved_sources:

            print(
                f"- {source.chunk_id} | "
                f"{source.source} | "
                f"{source.section} | "
                f"Distance: {source.distance:.4f}"
            )

        print("\nCITED SOURCES:")

        for source in result.sources:

            print(f"- {source.source}: " f"{source.section}")

        if result.error:

            print("[ERROR]", result.error)

        elif result.answer_found == case["expected"]:

            passed += 1

            print("[PASS]")

        else:

            print("[FAIL]")

    print("\n" + "=" * 60)

    print(f"PASSED: {passed}/{len(cases)}")

    if passed != len(cases):

        raise SystemExit(1)


if __name__ == "__main__":

    main()
