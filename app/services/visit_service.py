from app.database.postgres import SessionLocal

from app.repositories.visit_repository import VisitRepository

from app.services.schedule_service import ScheduleService

from app.schemas.api import VisitResponse, TomorrowVisitsResponse


class VisitService:

    def get_tomorrow_visits(self) -> TomorrowVisitsResponse:

        schedule_date = ScheduleService.get_tomorrow_date()

        with SessionLocal() as session:

            repository = VisitRepository(session)

            visits = repository.get_by_date(schedule_date)

            results = []

            for visit in visits:

                customer = visit.customer

                allocation = repository.get_active_allocation(visit.id)

                technician_name = None
                scheduled_time = None

                if allocation:

                    technician_name = allocation.slot.technician.name

                    scheduled_time = allocation.slot.start_time

                results.append(
                    VisitResponse(
                        visit_id=visit.id,
                        customer_id=customer.id,
                        customer_name=customer.name,
                        appliance=visit.appliance,
                        problem=visit.problem,
                        address=customer.address,
                        landmark=customer.landmark,
                        visit_date=visit.visit_date,
                        preferred_time=visit.preferred_time,
                        status=visit.status,
                        do_not_call=customer.do_not_call,
                        technician_name=technician_name,
                        scheduled_time=scheduled_time,
                    )
                )

            results.sort(key=lambda item: item.visit_id)

            return TomorrowVisitsResponse(
                schedule_date=schedule_date, total_visits=len(results), visits=results
            )
