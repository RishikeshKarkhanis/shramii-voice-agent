from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Technician


class TechnicianRepository:

    def __init__(self, session: Session):

        self.session = session

    def get_by_id(self, technician_id: int) -> Technician | None:

        return self.session.get(Technician, technician_id)

    def get_all(self) -> list[Technician]:

        statement = select(Technician).order_by(Technician.id)

        return list(self.session.scalars(statement).all())

    def get_active(self) -> list[Technician]:

        statement = (
            select(Technician)
            .where(Technician.is_active.is_(True))
            .order_by(Technician.id)
        )

        return list(self.session.scalars(statement).all())

    @staticmethod
    def matches_specialization(technician: Technician, appliance: str) -> bool:

        specializations = {
            item.strip().casefold() for item in technician.specialization.split(",")
        }

        return (
            appliance.strip().casefold() in specializations
            or "general" in specializations
        )

    def get_eligible(self, appliance: str) -> list[Technician]:

        technicians = self.get_active()

        eligible = [
            technician
            for technician in technicians
            if self.matches_specialization(technician, appliance)
        ]

        # Prefer appliance specialists over general technicians.

        return sorted(
            eligible,
            key=lambda technician: (
                appliance.strip().casefold()
                not in {
                    item.strip().casefold()
                    for item in technician.specialization.split(",")
                },
                technician.id,
            ),
        )
