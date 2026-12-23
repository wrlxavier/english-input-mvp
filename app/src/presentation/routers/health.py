"""Health check routes."""

from fastapi import APIRouter

from presentation.schemas.health import HealthResponseSchema

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponseSchema)
def health() -> HealthResponseSchema:
    """Return basic liveness status for the local server."""
    return HealthResponseSchema(status="ok")
