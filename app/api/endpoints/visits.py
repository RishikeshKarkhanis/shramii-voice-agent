import logging

from fastapi import APIRouter, HTTPException

from app.services.visit_service import VisitService

from app.schemas.api import TomorrowVisitsResponse

logger = logging.getLogger(__name__)


router = APIRouter(prefix="/visits", tags=["Visits"])


@router.get(
    "/tomorrow",
    response_model=TomorrowVisitsResponse,
    summary="Get tomorrow's appointments",
    description=(
        "Retrieve tomorrow's customer appointments "
        "along with their current status, appliance "
        "details and active technician allocations."
    ),
)
def get_tomorrow_visits():

    try:

        service = VisitService()

        return service.get_tomorrow_visits()

    except Exception:

        logger.exception("Failed to retrieve tomorrow's visits")

        raise HTTPException(
            status_code=500, detail="Unable to retrieve tomorrow's appointments"
        )
