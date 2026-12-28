from uuid import uuid4

from app.services.detail_service import DetailService

from app.schemas.details import DetailExecutionInput, DetailIntent

from app.repositories.log_repository import LogRepository

from app.database.postgres import SessionLocal

from app.repositories.visit_repository import VisitRepository


def main():

    service = DetailService()

    log_repo = LogRepository()

    run_id = f"DETAIL-SERVICE-TEST-{uuid4()}"

    try:

        print("=" * 60)
        print("DETAIL SERVICE INTEGRATION TEST")
        print("=" * 60)

        request = DetailExecutionInput(
            run_id=run_id,
            visit_id=1,
            initial_intent=DetailIntent.CONFIRM,
            responses=[
                "Mera AC cooling nahi kar raha hai.",
                "C21 Mall ke paas.",
                "Dopahar 3 baje.",
            ],
        )

        result = service.execute(request)

        for message in result.conversation:

            print(f"{message.role.upper()}: " f"{message.content}")

        print("\nFINAL EXTRACTED DETAILS:")

        print(result.final_result.details.model_dump_json(indent=2))

        assert result.final_result.next_action.value == ("decision_agent")

        assert result.final_result.completed

        assert result.transcript_id is not None

        assert result.extracted_details_id is not None

        assert result.logging_error is None

        print("\n[PASS] Conversation completed")

        print("[PASS] Transcript saved:", result.transcript_id)

        print("[PASS] Extracted JSON saved:", result.extracted_details_id)

        # Verify MongoDB persistence.

        logs = log_repo.get_run_logs(run_id)

        assert len(logs["transcripts"]) == 1

        assert len(logs["extracted_details"]) == 1

        print("[PASS] MongoDB documents retrieved")

        # Verify original allocation remains unchanged.

        with SessionLocal() as session:

            visit_repo = VisitRepository(session)

            allocation = visit_repo.get_active_allocation(1)

            assert allocation.slot.start_time.hour == 9

        print("[PASS] Original appointment unchanged")

        print("\n" + "=" * 60)

        print("ALL DETAIL SERVICE TESTS PASSED")

        print("=" * 60)

    finally:

        log_repo.transcripts.delete_many({"run_id": run_id})

        log_repo.extracted_details.delete_many({"run_id": run_id})

        print("Temporary test documents removed.")


if __name__ == "__main__":

    main()
