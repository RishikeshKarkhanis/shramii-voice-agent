from uuid import uuid4

from langchain_core.tracers.langchain import wait_for_all_tracers

from langsmith import Client

from app.services.calling_service import CallingService

from app.schemas.call import CallExecutionInput


def test_successful_trace(service):

    print("\nGenerating successful trace...")

    result = service.execute(
        CallExecutionInput(
            run_id=f"TRACE-SUCCESS-{uuid4()}", visit_id=1, responses=["7", "1"]
        )
    )

    print("Intent:", result.final_result.intent.value)

    print("Next action:", result.final_result.next_action.value)

    print("Attempts:", len(result.attempts))

    print("Transcript ID:", result.transcript_id)

    print("Logging error:", result.logging_error)

    assert result.logging_error is None


def test_failed_trace(service):

    print("\nGenerating failed trace...")

    try:

        service.execute(
            CallExecutionInput(
                run_id=f"TRACE-FAILURE-{uuid4()}", visit_id=999999, responses=["1"]
            )
        )

    except ValueError as error:

        print("Expected failure:", error)

    else:

        raise AssertionError("Expected nonexistent visit to fail")


def main():

    service = CallingService()

    try:

        test_successful_trace(service)

        test_failed_trace(service)

    finally:

        wait_for_all_tracers()

        Client().flush()

        print("\nTrace flushing requested.")
        print("Verify both traces in LangSmith.")


if __name__ == "__main__":

    main()
