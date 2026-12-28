import logging

from threading import Lock

from fastapi import APIRouter, HTTPException
from fastapi.responses import JSONResponse

from app.schemas.api import BatchSimulationRequest

from app.schemas.simulation import SimulationResult

from app.services.simulation_service import SimulationService

from fastapi import Path

from app.schemas.api import IndividualSimulationRequest, IndividualSimulationResponse

from app.services.simulation_service import VisitNotFoundError, VisitNotEligibleError

logger = logging.getLogger(__name__)


router = APIRouter(prefix="/simulation", tags=["Simulation"])


simulation_lock = Lock()


@router.post(
    "/run",
    response_model=SimulationResult,
    summary="Run complete batch simulation",
    description=(
        "Execute the default multi-agent simulation, "
        "process customer responses, update technician "
        "schedules, allocate waiting-list customers "
        "and persist audit logs."
    ),
    responses={
        409: {"description": "Another simulation is running"},
        500: {"description": "Simulation execution failed"},
    },
)
def run_simulation(request: BatchSimulationRequest):

    acquired = simulation_lock.acquire(blocking=False)

    if not acquired:

        raise HTTPException(
            status_code=409, detail="Another simulation is already running"
        )

    try:

        service = SimulationService()

        result = service.run_batch()

        if not result.success:
            conflict_markers = (
                "Unexpected scenario visit IDs",
                "Missing scenario visit IDs",
            )

            is_conflict = any(
                marker in error
                for error in result.errors
                for marker in conflict_markers
            )

            status_code = 409 if is_conflict else 500

            return JSONResponse(
                status_code=status_code, content=result.model_dump(mode="json")
            )

        return result

    except Exception:

        logger.exception("Batch simulation execution failed")

        raise HTTPException(
            status_code=500, detail="Unable to execute batch simulation"
        )

    finally:

        simulation_lock.release()


@router.post(
    "/visit/{visit_id}",
    response_model=IndividualSimulationResponse,
    summary="Simulate individual customer workflow",
    description=(
        "Execute the customer LangGraph workflow "
        "and prepare a scheduling decision without "
        "applying batch scheduling."
    ),
    responses={
        409: {
            "description": (
                "Another simulation is running or "
                "the scenario conflicts with current bookings"
            )
        },
        500: {"description": "Simulation execution failed"},
    },
)
def simulate_individual_visit(
    request: IndividualSimulationRequest, visit_id: int = Path(gt=0)
):

    acquired = simulation_lock.acquire(blocking=False)

    if not acquired:

        raise HTTPException(
            status_code=409, detail="Another simulation is already running"
        )

    try:

        service = SimulationService()

        result = service.run_individual(visit_id=visit_id, request=request)

        if not result.success:

            return JSONResponse(status_code=500, content=result.model_dump(mode="json"))

        return result

    except VisitNotFoundError as exc:

        raise HTTPException(status_code=404, detail=str(exc))

    except VisitNotEligibleError as exc:

        raise HTTPException(status_code=409, detail=str(exc))

    except Exception:

        logger.exception("Individual simulation failed")

        raise HTTPException(
            status_code=500, detail="Unable to execute customer workflow"
        )

    finally:

        simulation_lock.release()
