from datetime import time
from uuid import uuid4

from app.database.postgres import SessionLocal

from app.agents.decision_agent import DecisionAgent

from app.services.alternative_service import AlternativeService

from app.schemas.decision import DecisionInput, DecisionIntent, DecisionAction


def main():

    service = AlternativeService()

    with SessionLocal() as session:

        try:

            agent = DecisionAgent(session)

            request = DecisionInput(
                run_id=f"ALT-INTEGRATION-{uuid4()}",
                visit_id=1,
                customer_id=1,
                appliance="AC",
                intent=DecisionIntent.RESCHEDULE,
                preferred_time=time(12, 0),
                alternative_responses=["The first option works for me."],
            )

            result = agent.process(request)

            assert result.action == (DecisionAction.OFFER_ALTERNATIVES)

            print("\nOFFERED ALTERNATIVES:")

            for index, slot in enumerate(result.alternatives, start=1):

                print(index, slot.start_time, slot.technician_name)

            expected_time = result.alternatives[0].start_time

            final_result = agent.process_alternative_responses(request, result, service)

            print("\nFINAL DECISION:")

            print(final_result.model_dump_json(indent=2))

            assert final_result.action == (DecisionAction.RESCHEDULED)

            assert final_result.assigned_slot.start_time == expected_time

            assert final_result.released_slot is not None

            print("\n[PASS] Alternative slot rescheduling")

        finally:

            session.rollback()

            print("All database changes rolled back.")


if __name__ == "__main__":

    main()
