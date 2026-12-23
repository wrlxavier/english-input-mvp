"""Pydantic schemas for health check endpoints."""

from pydantic import BaseModel


class HealthResponseSchema(BaseModel):
    """Basic liveness response returned by ``GET /health``."""

    status: str
