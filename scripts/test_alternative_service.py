from datetime import date, time
from uuid import uuid4

from app.schemas.decision import SlotOption

from app.schemas.alternative import AlternativeInput, AlternativeIntent

from app.services.alternative_service import AlternativeService


def main():

    service = AlternativeService()

    alternatives = [
        SlotOption(
            slot_id=index,
            technician_id=1,
            technician_name="Rajesh Sharma",
            specialization="AC, Refrigerator",
            slot_date=date.today(),
            start_time=time(hour, 0),
            end_time=time(hour + 1, 0),
        )
        for index, hour in enumerate([15, 16, 11], start=1)
    ]

    cases = [
        ("3 PM works for me", "accept", 1),
        ("Dopahar 4 baje aa jana", "accept", 2),
        ("The second option is fine", "accept", 2),
        ("None of these times work", "decline", None),
        ("Maybe sometime later", "ambiguous", None),
        ("I want 7 PM", "ambiguous", None),
        ("Just cancel my appointment", "cancel", None),
        ("Do not call me again", "opt_out", None),
        ("AC se jalne ki smell aa rahi hai", "urgent", None),
    ]

    passed = 0

    for response, expected_intent, expected_slot in cases:

        result = service.interpret(
            AlternativeInput(
                run_id=f"ALT-TEST-{uuid4()}",
                visit_id=1,
                customer_id=1,
                response=response,
                alternatives=alternatives,
            )
        )

        selected_id = result.selected_slot.slot_id if result.selected_slot else None

        success = (
            result.error is None
            and result.intent.value == expected_intent
            and selected_id == expected_slot
        )

        print("\nResponse:", response)

        print(result.model_dump_json(indent=2))

        print("[PASS]" if success else "[FAIL]")

        passed += int(success)

    print(f"\nPASSED: {passed}/{len(cases)}")

    if passed != len(cases):

        raise SystemExit(1)


if __name__ == "__main__":

    main()
