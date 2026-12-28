from uuid import uuid4

from app.database.postgres import SessionLocal
from app.database.models import Visit

from app.agents.decision_agent import DecisionAgent

from app.schemas.decision import DecisionInput, DecisionIntent


def main():

    with SessionLocal() as session:

        original_status = session.get(Visit, 1).status

    try:

        with SessionLocal.begin() as session:

            agent = DecisionAgent(session)

            result = agent.process(
                DecisionInput(
                    run_id=f"ROLLBACK-{uuid4()}",
                    visit_id=1,
                    customer_id=1,
                    appliance="AC",
                    intent=DecisionIntent.CANCEL,
                )
            )

            assert result.released_slot is not None

            print("[PASS] Temporary cancellation executed")

            raise RuntimeError("Simulated transaction failure")

    except RuntimeError as exc:

        if str(exc) != "Simulated transaction failure":
            raise

        print("[PASS] Simulated failure caught")

    with SessionLocal() as session:

        visit = session.get(Visit, 1)

        agent = DecisionAgent(session)

        allocation = agent.schedule_repo.get_active_allocation(1)

        assert visit.status == original_status

        assert allocation is not None

        print("[PASS] Original visit status restored")
        print("[PASS] Original allocation restored")

    print("\nALL ROLLBACK TESTS PASSED")


if __name__ == "__main__":
    main()
