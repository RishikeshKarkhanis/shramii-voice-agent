from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.database.models import CallResponse
from app.schemas.call import CallResult


class CallRepository:

    def __init__(self, session: Session):

        self.session = session

    def save_response(self, result: CallResult) -> CallResponse:

        if result.skipped:

            raise ValueError("Skipped calls are not actual call responses")

        record = CallResponse(
            run_id=result.run_id,
            visit_id=result.visit_id,
            attempt_number=result.attempt_number,
            raw_response=result.raw_response,
            intent=result.intent.value,
            call_status=result.call_status.value,
        )

        self.session.add(record)

        self.session.flush()

        return record

    def get_by_visit(self, visit_id: int) -> list[CallResponse]:

        statement = (
            select(CallResponse)
            .where(CallResponse.visit_id == visit_id)
            .order_by(CallResponse.created_at, CallResponse.id)
        )

        return list(self.session.scalars(statement).all())

    def get_by_run(self, run_id: str) -> list[CallResponse]:

        statement = (
            select(CallResponse)
            .where(CallResponse.run_id == run_id)
            .order_by(CallResponse.visit_id, CallResponse.attempt_number)
        )

        return list(self.session.scalars(statement).all())

    def get_attempts(self, run_id: str, visit_id: int) -> list[CallResponse]:

        statement = (
            select(CallResponse)
            .where(CallResponse.run_id == run_id, CallResponse.visit_id == visit_id)
            .order_by(CallResponse.attempt_number)
        )

        return list(self.session.scalars(statement).all())

    def get_latest_response(self, run_id: str, visit_id: int) -> CallResponse | None:

        statement = (
            select(CallResponse)
            .where(CallResponse.run_id == run_id, CallResponse.visit_id == visit_id)
            .order_by(CallResponse.attempt_number.desc())
            .limit(1)
        )

        return self.session.scalar(statement)

    def count_attempts(self, run_id: str, visit_id: int) -> int:

        statement = (
            select(func.count())
            .select_from(CallResponse)
            .where(CallResponse.run_id == run_id, CallResponse.visit_id == visit_id)
        )

        return self.session.scalar(statement) or 0
