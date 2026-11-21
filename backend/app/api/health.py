import logging

from fastapi import APIRouter, Response

from app.database import check_connection

router = APIRouter()
logger = logging.getLogger("health")


@router.get("/health")
def health(response: Response) -> dict[str, str]:
    try:
        check_connection()
    except Exception as exc:
        logger.error("database health check failed: %s", type(exc).__name__)
        response.status_code = 503
        return {"status": "error", "db": "error"}
    return {"status": "ok", "db": "ok"}
