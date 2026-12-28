from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database.postgres import test_connection as test_postgres
from app.database.mongodb import test_connection as test_mongo

router = APIRouter()
settings = get_settings()


@router.get("/health")
def health_check():
    return {
        "application": settings.app_name,
        "environment": settings.app_env,
        "status": "running",
    }


@router.get("/health/services")
def service_health_check():

    services = {}

    try:
        services["postgresql"] = "connected" if test_postgres() else "disconnected"
    except Exception:
        services["postgresql"] = "disconnected"

    try:
        services["mongodb"] = "connected" if test_mongo() else "disconnected"
    except Exception:
        services["mongodb"] = "disconnected"

    healthy = all(status == "connected" for status in services.values())

    return JSONResponse(
        status_code=200 if healthy else 503,
        content={"status": "healthy" if healthy else "degraded", "services": services},
    )
