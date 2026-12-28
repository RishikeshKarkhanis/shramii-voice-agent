import logging

from fastapi import APIRouter, HTTPException, Path

from app.repositories.log_repository import LogRepository

from app.schemas.api import RunLogsResponse

logger = logging.getLogger(__name__)


router = APIRouter(prefix="/logs", tags=["Audit Logs"])


@router.get(
    "/{run_id}",
    response_model=RunLogsResponse,
    summary="Get simulation audit logs",
    description=(
        "Retrieve customer transcripts, extracted JSON, "
        "agent decisions, waiting-list allocation logs "
        "and human handoffs associated with a run."
    ),
)
def get_run_logs(run_id: str = Path(min_length=1, max_length=100)):

    try:

        repository = LogRepository()

        logs = repository.get_run_logs(run_id)

        response = RunLogsResponse.model_validate(logs)

        has_records = any(
            [
                response.transcripts,
                response.extracted_details,
                response.decisions,
                response.waiting_list_logs,
                response.human_handoffs,
            ]
        )

    except Exception:

        logger.exception("Failed to retrieve simulation audit logs")

        raise HTTPException(
            status_code=500, detail="Unable to retrieve simulation audit logs"
        )

    if not has_records:

        raise HTTPException(
            status_code=404, detail="No audit records found for this run"
        )

    return response
