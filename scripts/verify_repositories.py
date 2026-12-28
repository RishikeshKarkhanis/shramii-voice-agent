from uuid import uuid4

from app.database.postgres import SessionLocal

from app.repositories.customer_repository import CustomerRepository

from app.repositories.visit_repository import VisitRepository

from app.repositories.call_repository import CallRepository

from app.agents.calling_agent import CallingAgent
from app.schemas.call import CallInput


def verify_repositories():

    run_id = f"TEST-{uuid4()}"

    agent = CallingAgent()

    with SessionLocal() as session:

        try:

            customer_repo = CustomerRepository(session)

            visit_repo = VisitRepository(session)

            call_repo = CallRepository(session)

            # ==================================
            # TEST 1: CUSTOMER RETRIEVAL
            # ==================================

            customer = customer_repo.get_by_id(1)

            assert customer is not None

            print("[PASS] Customer retrieved:", customer.name)

            # ==================================
            # TEST 2: TOMORROW'S VISITS
            # ==================================

            visits = visit_repo.get_tomorrow_visits()

            assert len(visits) == 10

            print("[PASS] Tomorrow's visits:", len(visits))

            # ==================================
            # TEST 3: ACTIVE ALLOCATION
            # ==================================

            allocation = visit_repo.get_active_allocation(1)

            assert allocation is not None

            print(
                "[PASS] Active allocation:",
                allocation.slot.technician.name,
                allocation.slot.start_time,
            )

            # ==================================
            # TEST 4: INVALID RESPONSE
            # ==================================

            first_result = agent.process(
                CallInput(
                    run_id=run_id,
                    visit_id=1,
                    customer_id=1,
                    raw_response="7",
                    attempt_number=1,
                )
            )

            call_repo.save_response(first_result)

            print("[PASS] Invalid response saved")

            # ==================================
            # TEST 5: VALID RESPONSE AFTER RETRY
            # ==================================

            second_result = agent.process(
                CallInput(
                    run_id=run_id,
                    visit_id=1,
                    customer_id=1,
                    raw_response="1",
                    attempt_number=2,
                )
            )

            call_repo.save_response(second_result)

            print("[PASS] Confirmation response saved")

            # ==================================
            # TEST 6: VERIFY CALL HISTORY
            # ==================================

            attempts = call_repo.get_attempts(run_id, 1)

            assert len(attempts) == 2

            assert attempts[0].intent == "invalid"

            assert attempts[1].intent == "confirm"

            assert call_repo.count_attempts(run_id, 1) == 2

            print("[PASS] Both call attempts preserved")

            # ==================================
            # TEST 7: OPT-OUT PERSISTENCE
            # ==================================

            opt_out_result = agent.process(
                CallInput(
                    run_id=run_id,
                    visit_id=8,
                    customer_id=8,
                    raw_response="Do not call me again",
                )
            )

            call_repo.save_response(opt_out_result)

            customer_repo.set_do_not_call(8)

            assert customer_repo.is_opted_out(8)

            print("[PASS] Customer opt-out updated")

            # ==================================
            # TEST 8: NO ANSWER
            # ==================================

            no_answer_result = agent.process(
                CallInput(run_id=run_id, visit_id=2, customer_id=2, raw_response=None)
            )

            call_repo.save_response(no_answer_result)

            latest = call_repo.get_latest_response(run_id, 2)

            assert latest.raw_response is None

            assert latest.intent == "no_answer"

            print("[PASS] No-answer response saved")

            print()
            print("ALL REPOSITORY CHECKS PASSED")

        finally:

            session.rollback()

            print("Temporary changes rolled back.")


if __name__ == "__main__":

    verify_repositories()
