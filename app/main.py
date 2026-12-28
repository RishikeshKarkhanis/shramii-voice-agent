import logging

from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.config import get_settings
from app.api.routes import router
from app.database.postgres import engine
from app.database.mongodb import close_connection

from app.api.exceptions import register_exception_handlers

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


API_DESCRIPTION = """
## Shramii Voice AI Agent

A multi-agent customer appointment management system
built using LangGraph, LangChain and FastAPI.

### Core capabilities

- DTMF-based customer calling simulation
- Hindi and English customer conversations
- Structured repair detail extraction
- RAG-based FAQ and pricing assistance
- Intelligent technician scheduling
- Waiting-list allocation
- Human escalation for urgent or ambiguous cases
- PostgreSQL and MongoDB persistence
- LangSmith observability

### Simulation workflow

1. Retrieve tomorrow's appointments.
2. Execute the default batch simulation.
3. Retrieve the final technician schedule.
4. Review human handoffs.
5. Inspect simulation audit logs.

### Important notes

- All customers and appointments use mock data.
- No actual phone calls are placed.
- Individual simulations prepare scheduling decisions.
- Batch simulations apply scheduling decisions.
- This API is intended for local demonstration.
"""

TAGS_METADATA = [
    {
        "name": "Health",
        "description": ("Application health and external " "service connectivity."),
    },
    {
        "name": "Visits",
        "description": (
            "Retrieve customer appointments " "and current booking information."
        ),
    },
    {
        "name": "Simulation",
        "description": (
            "Execute complete batch simulations " "or individual customer workflows."
        ),
    },
    {
        "name": "Schedule",
        "description": ("Retrieve the final technician-wise " "appointment schedule."),
    },
    {
        "name": "Human Handoffs",
        "description": (
            "Inspect pending human escalations " "and urgent safety cases."
        ),
    },
    {
        "name": "Audit Logs",
        "description": (
            "Inspect transcripts, extracted JSON, "
            "decisions and waiting-list activity."
        ),
    },
]

app = FastAPI(
    title="Shramii Voice AI Agent",
    description=API_DESCRIPTION,
    version="1.0.0",
    lifespan=lifespan,
    openapi_tags=TAGS_METADATA,
    docs_url="/docs",
    redoc_url="/redoc",
)

register_exception_handlers(app)


app.include_router(router, prefix="/api")


@app.get("/")
def root():
    return {
        "application": settings.app_name,
        "version": "1.0.0",
        "status": "running",
        "documentation": "/docs",
    }
