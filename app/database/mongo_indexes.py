from pymongo import ASCENDING, DESCENDING

from app.database.mongodb import get_collection


def create_indexes():

    # ======================================
    # CALL TRANSCRIPTS
    # ======================================

    transcripts = get_collection("call_transcripts")

    transcripts.create_index([("run_id", ASCENDING), ("visit_id", ASCENDING)])

    transcripts.create_index([("customer_id", ASCENDING), ("created_at", DESCENDING)])

    # ======================================
    # EXTRACTED DETAILS
    # ======================================

    extracted = get_collection("extracted_details")

    extracted.create_index([("run_id", ASCENDING), ("visit_id", ASCENDING)])

    extracted.create_index([("urgent", ASCENDING), ("created_at", DESCENDING)])

    # ======================================
    # DECISION LOGS
    # ======================================

    decisions = get_collection("decision_logs")

    decisions.create_index([("run_id", ASCENDING), ("visit_id", ASCENDING)])

    decisions.create_index([("human_handoff", ASCENDING), ("created_at", DESCENDING)])

    # ======================================
    # HUMAN HANDOFFS
    # ======================================

    handoffs = get_collection("human_handoffs")

    handoffs.create_index([("run_id", ASCENDING), ("visit_id", ASCENDING)])

    handoffs.create_index(
        [("status", ASCENDING), ("priority", ASCENDING), ("created_at", ASCENDING)]
    )

    # ======================================
    # WAITING LIST LOGS (NEW)
    # ======================================

    waiting_list_logs = get_collection("waiting_list_logs")

    waiting_list_logs.create_index(
        [("run_id", ASCENDING), ("waiting_list_id", ASCENDING)]
    )

    waiting_list_logs.create_index(
        [("customer_id", ASCENDING), ("created_at", DESCENDING)]
    )

    waiting_list_logs.create_index(
        [("human_handoff", ASCENDING), ("created_at", DESCENDING)]
    )

    print("MongoDB indexes created successfully!")


if __name__ == "__main__":
    create_indexes()
