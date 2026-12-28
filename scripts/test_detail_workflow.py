from uuid import uuid4

from app.services.detail_service import DetailService

from app.schemas.details import DetailExecutionInput, DetailIntent, DetailAction


def main():

    service = DetailService()

    cases = [
        {
            "name": "Known FAQ followed by complete details",
            "responses": [
                "Mera AC cooling nahi kar raha hai.",
                "AC servicing ka kitna charge hai?",
                "C21 Mall ke paas.",
                "Dopahar 3 baje.",
            ],
            "expected_action": DetailAction.DECISION_AGENT,
            "expected_rag_found": True,
        },
        {
            "name": "Unknown spare part replacement cost",
            "responses": [
                "My AC is not cooling.",
                "Exactly how much will it cost to replace " "the AC compressor?",
            ],
            "expected_action": DetailAction.HUMAN_HANDOFF,
            "expected_rag_found": False,
        },
        {
            "name": "Normal conversation without FAQ",
            "responses": ["My AC is not cooling.", "Near C21 Mall.", "9 AM is fine."],
            "expected_action": DetailAction.DECISION_AGENT,
            "expected_rag_found": None,
        },
    ]

    passed = 0

    for case in cases:

        run_id = f"WORKFLOW-TEST-{uuid4()}"

        try:

            print("\n" + "=" * 60)

            print("SCENARIO:", case["name"])

            result = service.execute(
                DetailExecutionInput(
                    run_id=run_id,
                    visit_id=1,
                    initial_intent=DetailIntent.CONFIRM,
                    responses=case["responses"],
                )
            )

            print("\nCONVERSATION:")

            for message in result.conversation:

                print(f"{message.role.upper()}: " f"{message.content}")

            print("\nEXTRACTED DETAILS:")

            print(result.final_result.details.model_dump_json(indent=2))

            print("\nRAG RESULTS:")

            for rag in result.rag_results:

                print("Question:", rag.question)

                print("Answer:", rag.answer)

                print("Answer found:", rag.answer_found)

                print("Human handoff:", rag.human_handoff)

                for source in rag.sources:

                    print(f"Source: {source.source} " f"({source.section})")

            print("\nFINAL ACTION:", result.final_result.next_action.value)

            assert result.final_result.next_action == case["expected_action"]

            if case["expected_rag_found"] is not None:

                assert len(result.rag_results) == 1

                assert result.rag_results[0].error is None

                assert result.rag_results[0].answer_found == case["expected_rag_found"]

            else:

                assert len(result.rag_results) == 0

            assert result.transcript_id is not None

            assert result.extracted_details_id is not None

            assert result.logging_error is None

            passed += 1

            print("\n[PASS]")

        except Exception as exc:

            print("\n[FAIL]", exc)

        finally:

            service.log_repository.transcripts.delete_many({"run_id": run_id})

            service.log_repository.extracted_details.delete_many({"run_id": run_id})

    print("\n" + "=" * 60)

    print(f"PASSED: {passed}/{len(cases)}")

    if passed != len(cases):

        raise SystemExit(1)


if __name__ == "__main__":

    main()
