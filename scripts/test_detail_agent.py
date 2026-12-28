from datetime import time
from uuid import uuid4

from app.agents.detail_agent import DetailAgent

from app.schemas.details import DetailInput, DetailMessage


def main():

    agent = DetailAgent()

    test_cases = [
        {
            "name": "Complete Hinglish response",
            "response": (
                "Mera AC cooling nahi kar raha hai, "
                "C21 Mall ke paas ghar hai, "
                "kal dopahar 3 baje aa jana."
            ),
            "expected_action": "decision_agent",
        },
        {
            "name": "Missing information",
            "response": "My AC is not cooling.",
            "expected_action": "ask_question",
        },
        {
            "name": "Changed customer intent",
            "response": "Actually, I will not be home.",
            "expected_action": "clarify",
        },
        {
            "name": "Explicit cancellation",
            "response": "Please cancel my appointment.",
            "expected_action": "decision_agent",
        },
        {
            "name": "Ambiguous appointment time",
            "response": "Come sometime after lunch, maybe.",
            "expected_action": "clarify",
        },
        {
            "name": "Urgent safety issue",
            "response": "AC se jalne ki smell aa rahi hai.",
            "expected_action": "human_handoff",
        },
        {
            "name": "Unknown repair cost question",
            "response": (
                "Exactly how much will it cost " "to replace my AC control board?"
            ),
            "expected_action": "rag",
        },
        {
            "name": "Customer opt-out",
            "response": "Do not call me again.",
            "expected_action": "decision_agent",
        },
    ]

    passed = 0

    for case in test_cases:

        print("\n" + "=" * 60)

        print("TEST:", case["name"])

        print("CUSTOMER:", case["response"])

        request = DetailInput(
            run_id=f"DETAIL-TEST-{uuid4()}",
            visit_id=1,
            customer_id=1,
            appliance="AC",
            original_time=time(9, 0),
            conversation=[
                DetailMessage(
                    role="agent",
                    content=("Could you please describe " "your appliance problem?"),
                ),
                DetailMessage(role="customer", content=case["response"]),
            ],
        )

        result = agent.process(request)

        actual = result.next_action.value

        expected = case["expected_action"]

        print("\nEXTRACTED DETAILS:")

        print(result.details.model_dump_json(indent=2))

        print("\nAGENT:", result.message)

        print("REASON:", result.reason)

        print("EXPECTED ACTION:", expected)

        print("ACTUAL ACTION:", actual)

        if actual == expected:

            passed += 1

            print("[PASS]")

        else:

            print("[FAIL]")

    print("\n" + "=" * 60)

    print(f"PASSED: {passed}/{len(test_cases)}")


if __name__ == "__main__":

    main()
