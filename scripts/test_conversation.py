from datetime import time
from uuid import uuid4

from app.services.conversation_service import ConversationService

from app.schemas.details import DetailIntent


def main():

    service = ConversationService()

    cases = [
        {
            "name": "Normal Hinglish conversation",
            "responses": [
                "Mera AC cooling nahi kar raha hai.",
                "C21 Mall ke paas.",
                "Dopahar 3 baje.",
            ],
            "expected_action": "decision_agent",
        },
        {
            "name": "Changed customer intent",
            "responses": [
                "Actually, I will not be home.",
                "Please cancel my appointment.",
            ],
            "expected_action": "decision_agent",
        },
        {
            "name": "Unresolved ambiguous time",
            "responses": [
                "My AC is not cooling.",
                "Near C21 Mall.",
                "Come sometime after lunch, maybe.",
                "Maybe in the afternoon.",
                "I am not sure about the exact time.",
            ],
            "expected_action": "human_handoff",
        },
        {
            "name": "Urgent safety issue",
            "responses": ["AC se jalne ki smell aa rahi hai."],
            "expected_action": "human_handoff",
        },
        {
            "name": "Pause for RAG",
            "responses": ["How much does AC servicing cost?"],
            "expected_action": "rag",
        },
    ]

    passed = 0

    for case in cases:

        print("\n" + "=" * 60)
        print("TEST:", case["name"])
        print("=" * 60)

        state = service.start(
            run_id=f"CONV-TEST-{uuid4()}",
            visit_id=1,
            customer_id=1,
            appliance="AC",
            original_time=time(9, 0),
            initial_intent=DetailIntent.CONFIRM,
        )

        state = service.run(state, case["responses"])

        for message in state.conversation:

            print(f"{message.role.upper()}: " f"{message.content}")

        print("\nFINAL DETAILS:")

        print(state.details.model_dump_json(indent=2))

        actual = state.final_result.next_action.value

        print("\nCustomer turns:", state.turn_count)

        print("Clarifications:", state.clarification_attempts)

        print("Completed:", state.completed)

        print("Paused for RAG:", state.paused_for_rag)

        print("Expected:", case["expected_action"])

        print("Actual:", actual)

        if actual == case["expected_action"]:

            passed += 1
            print("[PASS]")

        else:

            print("[FAIL]")

    print("\n" + "=" * 60)

    print(f"PASSED: {passed}/{len(cases)}")


if __name__ == "__main__":

    main()
