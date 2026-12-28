from app.database.mongodb import get_collection

from app.schemas.documents import (
    CallTranscript,
    ExtractedDetails,
    DecisionLog,
    HumanHandoff,
)


class LogRepository:

    def __init__(self):

        self.transcripts = get_collection("call_transcripts")

        self.extracted_details = get_collection("extracted_details")

        self.decisions = get_collection("decision_logs")

        self.handoffs = get_collection("human_handoffs")

    # ======================================
    # SAVE DOCUMENTS
    # ======================================

    def save_transcript(self, transcript: CallTranscript) -> str:

        result = self.transcripts.insert_one(transcript.model_dump())

        return str(result.inserted_id)

    def save_extracted_details(self, details: ExtractedDetails) -> str:

        result = self.extracted_details.insert_one(details.model_dump())

        return str(result.inserted_id)

    def save_decision(self, decision: DecisionLog) -> str:

        result = self.decisions.insert_one(decision.model_dump())

        return str(result.inserted_id)

    def save_handoff(self, handoff: HumanHandoff) -> str:

        result = self.handoffs.insert_one(handoff.model_dump())

        return str(result.inserted_id)

    # ======================================
    # SERIALIZATION
    # ======================================

    @staticmethod
    def serialize(document: dict) -> dict:

        return {**document, "_id": str(document["_id"])}

    # ======================================
    # RETRIEVE LOGS
    # ======================================

    def get_transcripts(self, run_id: str) -> list[dict]:

        documents = self.transcripts.find({"run_id": run_id}).sort("created_at", 1)

        return [self.serialize(doc) for doc in documents]

    def get_extracted_details(self, run_id: str) -> list[dict]:

        documents = self.extracted_details.find({"run_id": run_id}).sort(
            "created_at", 1
        )

        return [self.serialize(doc) for doc in documents]

    def get_decisions(self, run_id: str) -> list[dict]:

        documents = self.decisions.find({"run_id": run_id}).sort("created_at", 1)

        return [self.serialize(doc) for doc in documents]

    def get_pending_handoffs(self) -> list[dict]:

        documents = self.handoffs.find({"status": "pending"}).sort(
            [("priority", 1), ("created_at", 1)]
        )

        return [self.serialize(doc) for doc in documents]

    def get_run_logs(self, run_id: str) -> dict:

        handoffs = self.handoffs.find({"run_id": run_id}).sort("created_at", 1)

        return {
            "run_id": run_id,
            "transcripts": self.get_transcripts(run_id),
            "extracted_details": self.get_extracted_details(run_id),
            "decisions": self.get_decisions(run_id),
            "handoffs": [self.serialize(doc) for doc in handoffs],
        }
