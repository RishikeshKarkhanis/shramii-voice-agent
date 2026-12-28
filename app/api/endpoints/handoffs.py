import logging

from fastapi import APIRouter, HTTPException

from app.repositories.log_repository import LogRepository

from app.schemas.api import HumanHandoffResponse, HandoffListResponse

logger = logging.getLogger(__name__)


router = APIRouter(prefix="/handoffs", tags=["Human Handoffs"])


@router.get(
    "",
    response_model=HandoffListResponse,
    summary="Get pending human handoffs",
    description=(
        "Retrieve pending human escalations from MongoDB. "
        "Urgent safety issues are prioritized over "
        "normal-priority escalations."
    ),
)
def get_pending_handoffs():

    try:

        repository = LogRepository()

        documents = repository.get_pending_handoffs()

        handoffs = []

        for document in documents:

            handoffs.append(
                HumanHandoffResponse(
                    handoff_id=str(document["_id"]),
                    run_id=document["run_id"],
                    visit_id=document["visit_id"],
                    customer_id=document["customer_id"],
                    category=document["category"],
                    priority=document["priority"],
                    reason=document["reason"],
                    status=document["status"],
                    created_at=document["created_at"],
                )
            )

        handoffs.sort(
            key=lambda item: (0 if item.priority == "high" else 1, item.created_at)
        )

        return HandoffListResponse(total_handoffs=len(handoffs), handoffs=handoffs)

    except Exception:

        logger.exception("Failed to retrieve pending handoffs")

        raise HTTPException(status_code=500, detail="Unable to retrieve human handoffs")
