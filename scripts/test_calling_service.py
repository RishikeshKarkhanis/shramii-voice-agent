from uuid import uuid4

from sqlalchemy import delete

from app.database.postgres import SessionLocal

from app.database.models import CallResponse, Customer

from app.database.mongodb import get_collection

from app.services.calling_service import CallingService

from app.schemas.call import CallExecutionInput

from app.repositories.call_repository import CallRepository


def test_calling_service():

    service = CallingService()

    run_id = f"TEST-CALL-{uuid4()}"

    test_cases = [
        {
            "visit_id": 1,
            "responses": ["7", "1"],
            "expected_intent": "confirm",
            "expected_action": "detail_agent",
            "expected_attempts": 2,
        },
        {
            "visit_id": 2,
            "responses": [None],
            "expected_intent": "no_answer",
            "expected_action": "decision_agent",
            "expected_attempts": 1,
        },
        {
            "visit_id": 4,
            "responses": ["3"],
            "expected_intent": "reschedule",
            "expected_action": "detail_agent",
            "expected_attempts": 1,
        },
        {
            "visit_id": 8,
            "responses": ["Do not call me again"],
            "expected_intent": "opt_out",
            "expected_action": "decision_agent",
            "expected_attempts": 1,
        },
        {
            "visit_id": 9,
            "responses": ["7", "8", "9"],
            "expected_intent": "invalid",
            "expected_action": "human_handoff",
            "expected_attempts": 3,
        },
        {
            "visit_id": 10,
            "responses": ["2"],
            "expected_intent": "cancel",
            "expected_action": "decision_agent",
            "expected_attempts": 1,
        },
    ]

    # Preserve original customer preference.

    with SessionLocal() as session:

        customer = session.get(Customer, 8)

        original_opt_out = customer.do_not_call

        assert not original_opt_out, "Test requires freshly seeded customer 8"

    try:

        for case in test_cases:

            result = service.execute(
                CallExecutionInput(
                    run_id=run_id,
                    visit_id=case["visit_id"],
                    responses=case["responses"],
                )
            )

            assert result.final_result.intent.value == case["expected_intent"]

            assert result.final_result.next_action.value == case["expected_action"]

            assert len(result.attempts) == case["expected_attempts"]

            assert result.transcript_id is not None

            assert result.logging_error is None

            print(
                f"[PASS] Visit {result.visit_id} | "
                f"Intent: {result.final_result.intent.value} | "
                f"Action: {result.final_result.next_action.value} | "
                f"Attempts: {len(result.attempts)}"
            )

        # ==================================
        # VERIFY COMMITTED POSTGRESQL DATA
        # ==================================

        with SessionLocal() as session:

            repo = CallRepository(session)

            records = repo.get_by_run(run_id)

            expected_count = sum(case["expected_attempts"] for case in test_cases)

            assert len(records) == expected_count

            print(f"\n[PASS] PostgreSQL: " f"{len(records)} committed responses")

            customer = session.get(Customer, 8)

            assert customer.do_not_call is True

            print("[PASS] Opt-out persisted")

        # ==================================
        # VERIFY EXISTING OPT-OUT
        # ==================================

        skipped = service.execute(
            CallExecutionInput(run_id=f"{run_id}-SKIP", visit_id=8, responses=["1"])
        )

        assert skipped.final_result.skipped is True

        assert skipped.final_result.next_action.value == "end"

        assert len(skipped.attempts) == 0

        assert skipped.transcript_id is not None

        print("[PASS] Previously opted-out customer skipped")

        # ==================================
        # VERIFY MONGODB DOCUMENTS
        # ==================================

        transcripts = get_collection("call_transcripts")

        count = transcripts.count_documents({"run_id": run_id})

        assert count == len(test_cases)

        print(f"[PASS] MongoDB: " f"{count} conversation transcripts")

        print("\nALL CALLING SERVICE TESTS PASSED")

    finally:

        # ==================================
        # CLEANUP POSTGRESQL TEST DATA
        # ==================================

        with SessionLocal() as session:

            with session.begin():

                session.execute(
                    delete(CallResponse).where(CallResponse.run_id == run_id)
                )

                customer = session.get(Customer, 8)

                customer.do_not_call = original_opt_out

        # ==================================
        # CLEANUP MONGODB TEST DATA
        # ==================================

        get_collection("call_transcripts").delete_many(
            {"run_id": {"$in": [run_id, f"{run_id}-SKIP"]}}
        )

        print("Temporary test records removed.")


if __name__ == "__main__":

    test_calling_service()
