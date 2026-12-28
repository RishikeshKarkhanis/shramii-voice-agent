from uuid import uuid4

from app.services.handoff_service import HandoffService

from app.schemas.handoff import HandoffInput, HandoffCategory


def main():

    service = HandoffService()

    run_id = f"HANDOFF-TEST-{uuid4()}"

    try:

        cases = [
            {
                "visit_id": 6,
                "customer_id": 6,
                "category": HandoffCategory.URGENT_SAFETY,
                "reason": "Burning smell reported from AC",
                "expected_priority": "high",
            },
            {
                "visit_id": 7,
                "customer_id": 7,
                "category": HandoffCategory.UNKNOWN_FAQ,
                "reason": "Exact repair cost unavailable",
                "expected_priority": "normal",
            },
            {
                "visit_id": 4,
                "customer_id": 4,
                "category": HandoffCategory.AMBIGUOUS_RESPONSE,
                "reason": "Preferred appointment time unclear",
                "expected_priority": "normal",
            },
        ]

        for case in cases:

            result = service.create(
                HandoffInput(
                    run_id=run_id,
                    visit_id=case["visit_id"],
                    customer_id=case["customer_id"],
                    category=case["category"],
                    reason=case["reason"],
                )
            )

            print(result.model_dump_json(indent=2))

            assert result.saved is True

            assert result.handoff_id is not None

            assert result.priority.value == (case["expected_priority"])

            print("[PASS]\n")

        count = service.log_repository.handoffs.count_documents(
            {"run_id": run_id, "status": "pending"}
        )

        assert count == 3

        print("ALL HANDOFF TESTS PASSED")

    finally:

        service.log_repository.handoffs.delete_many({"run_id": run_id})

        print("Temporary test documents removed.")


if __name__ == "__main__":

    main()
