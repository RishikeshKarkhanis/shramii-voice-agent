from datetime import time
from uuid import uuid4

from app.database.postgres import SessionLocal

from app.database.models import Visit, Customer

from app.agents.decision_agent import DecisionAgent

from app.schemas.decision import DecisionInput, DecisionIntent, DecisionAction

from app.schemas.handoff import HandoffCategory


def main():

    cases = [
        {
            "name": "Normal confirmation",
            "intent": DecisionIntent.CONFIRM,
            "preferred_time": time(9, 0),
            "expected": DecisionAction.CONFIRMED,
        },
        {
            "name": "Cancellation",
            "intent": DecisionIntent.CANCEL,
            "expected": DecisionAction.CANCELLED,
        },
        {
            "name": "Available rescheduling",
            "intent": DecisionIntent.RESCHEDULE,
            "preferred_time": time(15, 0),
            "expected": DecisionAction.RESCHEDULED,
        },
        {
            "name": "Unavailable requested slot",
            "intent": DecisionIntent.RESCHEDULE,
            "preferred_time": time(12, 0),
            "expected": DecisionAction.OFFER_ALTERNATIVES,
        },
        {
            "name": "No answer",
            "intent": DecisionIntent.NO_ANSWER,
            "expected": DecisionAction.PENDING,
        },
        {
            "name": "Customer opt-out",
            "intent": DecisionIntent.OPT_OUT,
            "expected": DecisionAction.OPTED_OUT,
        },
        {
            "name": "Urgent safety concern",
            "intent": DecisionIntent.CONFIRM,
            "urgent": True,
            "urgency_reason": "Burning smell from AC",
            "expected": DecisionAction.HUMAN_HANDOFF,
        },
        {
            "name": "Ambiguous rescheduling time",
            "intent": DecisionIntent.RESCHEDULE,
            "expected": DecisionAction.HUMAN_HANDOFF,
        },
        {
            "name": "Changed preferred time after confirmation",
            "intent": DecisionIntent.CONFIRM,
            "preferred_time": time(15, 0),
            "expected": DecisionAction.RESCHEDULED,
        },
        {
            "name": "Unknown FAQ handoff",
            "intent": DecisionIntent.HUMAN_HANDOFF,
            "human_handoff": True,
            "handoff_category": HandoffCategory.UNKNOWN_FAQ,
            "handoff_reason": "Exact repair cost unavailable",
            "expected": DecisionAction.HUMAN_HANDOFF,
        },
    ]

    passed = 0

    for case in cases:

        with SessionLocal() as session:

            try:

                agent = DecisionAgent(session)

                original = agent.schedule_repo.get_active_allocation(1)

                original_slot_id = original.slot_id

                payload = {
                    key: value
                    for key, value in case.items()
                    if key not in {"name", "expected"}
                }

                request = DecisionInput(
                    run_id=f"DECISION-TEST-{uuid4()}",
                    visit_id=1,
                    customer_id=1,
                    appliance="AC",
                    **payload,
                )

                result = agent.process(request)

                print("\n" + "=" * 60)

                print("SCENARIO:", case["name"])

                print(result.model_dump_json(indent=2))

                assert result.action == case["expected"]

                visit = session.get(Visit, 1)

                active = agent.schedule_repo.get_active_allocation(1)

                if result.action == DecisionAction.CANCELLED:

                    assert visit.status == "cancelled"

                    assert active is None

                    assert result.released_slot is not None

                    assert agent.slot_repo.is_available(original_slot_id)

                elif result.action == DecisionAction.RESCHEDULED:

                    assert visit.status == "rescheduled"

                    assert active is not None

                    assert active.slot_id != original_slot_id

                    assert active.slot.start_time == time(15, 0)

                    assert result.released_slot is not None

                else:

                    assert active is not None

                    assert active.slot_id == original_slot_id

                    assert result.released_slot is None

                if result.action == DecisionAction.CONFIRMED:

                    assert visit.status == "confirmed"

                if result.action == DecisionAction.PENDING:

                    assert visit.status == "pending"

                if result.action == DecisionAction.OPTED_OUT:

                    customer = session.get(Customer, 1)

                    assert customer.do_not_call is True

                if result.action == DecisionAction.OFFER_ALTERNATIVES:

                    assert result.alternatives

                if result.action == DecisionAction.HUMAN_HANDOFF:

                    assert result.human_handoff is True

                    assert visit.status == "human_handoff"

                if request.urgent:

                    assert result.urgent is True

                    assert result.handoff_category == (HandoffCategory.URGENT_SAFETY)

                passed += 1

                print("[PASS]")

            except Exception as exc:

                print("[FAIL]", repr(exc))

            finally:

                session.rollback()

    print("\n" + "=" * 60)

    print(f"PASSED: {passed}/{len(cases)}")

    print("All temporary database changes rolled back.")

    if passed != len(cases):

        raise SystemExit(1)


if __name__ == "__main__":

    main()
