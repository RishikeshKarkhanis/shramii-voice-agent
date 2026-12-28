from app.database.mongodb import get_collection

from app.schemas.documents import (
    CallTranscript,
    ExtractedDetails,
    DecisionLog,
    HumanHandoff,
    WaitingListLog,
)


class LogRepository:

    def __init__(self):

        self.transcripts = get_collection("call_transcripts")
        self.extracted_details = get_collection("extracted_details")
        self.decisions = get_collection("decision_logs")
        self.handoffs = get_collection("human_handoffs")
        self.waiting_list_logs = get_collection("waiting_list_logs")

    # ======================================
    # SERIALIZATION
    # ======================================

    @staticmethod
    def serialize(document):

        if document is None:
            return None

        document["_id"] = str(document["_id"])

        return document

    # ======================================
    # SAVE CALL TRANSCRIPT
    # ======================================

    def save_transcript(self, document: CallTranscript) -> str:

        result = self.transcripts.insert_one(document.model_dump())

        return str(result.inserted_id)

    # ======================================
    # SAVE EXTRACTED DETAILS
    # ======================================

    def save_extracted_details(self, document: ExtractedDetails) -> str:

        result = self.extracted_details.insert_one(document.model_dump())

        return str(result.inserted_id)

    # ======================================
    # SAVE DECISION LOG
    # ======================================

    def save_decision(self, document: DecisionLog) -> str:

        result = self.decisions.insert_one(document.model_dump())

        return str(result.inserted_id)

    # ======================================
    # SAVE HUMAN HANDOFF
    # ======================================

    def save_handoff(self, document: HumanHandoff) -> str:

        result = self.handoffs.insert_one(document.model_dump())

        return str(result.inserted_id)

    # ======================================
    # SAVE WAITING LIST LOG
    # ======================================

    def save_waiting_list_log(self, document: WaitingListLog) -> str:

        result = self.waiting_list_logs.insert_one(document.model_dump())

        return str(result.inserted_id)

    # ======================================
    # RETRIEVE CALL TRANSCRIPTS
    # ======================================

    def get_transcripts(self, run_id: str) -> list[dict]:

        documents = self.transcripts.find({"run_id": run_id}).sort("created_at", 1)

        return [self.serialize(document) for document in documents]

    # ======================================
    # RETRIEVE EXTRACTED DETAILS
    # ======================================

    def get_extracted_details(self, run_id: str) -> list[dict]:

        documents = self.extracted_details.find({"run_id": run_id}).sort(
            "created_at", 1
        )

        return [self.serialize(document) for document in documents]

    # ======================================
    # RETRIEVE DECISIONS
    # ======================================

    def get_decisions(self, run_id: str) -> list[dict]:

        documents = self.decisions.find({"run_id": run_id}).sort("created_at", 1)

        return [self.serialize(document) for document in documents]

    # ======================================
    # RETRIEVE WAITING LIST LOGS
    # ======================================

    def get_waiting_list_logs(self, run_id: str) -> list[dict]:

        documents = self.waiting_list_logs.find({"run_id": run_id}).sort(
            "created_at", 1
        )

        return [self.serialize(document) for document in documents]

    # ======================================
    # RETRIEVE PENDING HUMAN HANDOFFS
    # ======================================

    def get_pending_handoffs(self) -> list[dict]:

        documents = self.handoffs.find({"status": "pending"}).sort(
            [("priority", 1), ("created_at", 1)]
        )

        return [self.serialize(document) for document in documents]

    # ======================================
    # RETRIEVE COMPLETE RUN LOGS
    # ======================================

    def get_run_logs(self, run_id: str) -> dict:

        handoffs = self.handoffs.find({"run_id": run_id}).sort("created_at", 1)

        return {
            "run_id": run_id,
            "transcripts": self.get_transcripts(run_id),
            "extracted_details": self.get_extracted_details(run_id),
            "decisions": self.get_decisions(run_id),
            "waiting_list_logs": self.get_waiting_list_logs(run_id),
            "human_handoffs": [self.serialize(document) for document in handoffs],
        }
