from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database.models import Visit, FinalSchedule, TechnicianSlot


class VisitRepository:

    def __init__(self, session: Session):

        self.session = session

    def get_by_id(self, visit_id: int) -> Visit | None:

        statement = (
            select(Visit)
            .options(joinedload(Visit.customer))
            .where(Visit.id == visit_id)
        )

        return self.session.scalar(statement)

    def get_by_date(self, visit_date: date) -> list[Visit]:

        statement = (
            select(Visit)
            .options(joinedload(Visit.customer))
            .where(Visit.visit_date == visit_date)
            .order_by(Visit.id)
        )

        return list(self.session.scalars(statement).all())

    def get_tomorrow_visits(self) -> list[Visit]:

        tomorrow = datetime.now(ZoneInfo("Asia/Kolkata")).date() + timedelta(days=1)

        return self.get_by_date(tomorrow)

    def get_pending_calls(self, visit_date: date) -> list[Visit]:

        statement = (
            select(Visit)
            .join(Visit.customer)
            .options(joinedload(Visit.customer))
            .where(
                Visit.visit_date == visit_date,
                Visit.status.in_(["booked", "pending"]),
                Visit.customer.has(do_not_call=False),
            )
            .order_by(Visit.id)
        )

        return list(self.session.scalars(statement).all())

    def get_active_allocation(self, visit_id: int) -> FinalSchedule | None:

        statement = (
            select(FinalSchedule)
            .options(
                joinedload(FinalSchedule.slot).joinedload(TechnicianSlot.technician)
            )
            .where(FinalSchedule.visit_id == visit_id, FinalSchedule.status == "active")
        )

        return self.session.scalar(statement)

    def get_customer_visits(self, customer_id: int) -> list[Visit]:

        statement = (
            select(Visit)
            .where(Visit.customer_id == customer_id)
            .order_by(Visit.visit_date.desc())
        )

        return list(self.session.scalars(statement).all())
