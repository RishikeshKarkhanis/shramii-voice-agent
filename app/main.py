import logging

from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.config import get_settings
from app.api.routes import router
from app.database.postgres import engine
from app.database.mongodb import close_connection

settings = get_settings()

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info("Starting %s", settings.app_name)

    yield

    logger.info("Closing database connections")

    close_connection()
    engine.dispose()

    logger.info("Application shutdown complete")


app = FastAPI(
    title=settings.app_name,
    description=(
        "AI-powered appliance repair appointment " "confirmation and scheduling system."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


app.include_router(router, prefix="/api")


@app.get("/")
def root():
    return {
        "application": settings.app_name,
        "version": "1.0.0",
        "status": "running",
        "documentation": "/docs",
    }
