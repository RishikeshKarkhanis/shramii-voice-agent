import logging

from fastapi import APIRouter, HTTPException

from app.services.schedule_service import ScheduleService

from app.schemas.api import DailyScheduleResponse

logger = logging.getLogger(__name__)


router = APIRouter(prefix="/schedule", tags=["Schedule"])


@router.get(
    "/tomorrow",
    response_model=DailyScheduleResponse,
    summary="Get tomorrow's technician schedule",
    description=(
        "Retrieve all active appointments for tomorrow, "
        "grouped by technician and ordered by appointment time. "
        "Includes original bookings, confirmed appointments, "
        "rescheduled visits and allocated waiting-list customers."
    ),
)
def get_tomorrow_schedule():

    try:

        service = ScheduleService()

        schedule_date = service.get_tomorrow_date()

        schedule = service.get_grouped_schedule(schedule_date)

        return DailyScheduleResponse.model_validate(schedule)

    except Exception:

        logger.exception("Failed to retrieve technician schedule")

        raise HTTPException(
            status_code=500, detail="Unable to retrieve technician schedule"
        )
