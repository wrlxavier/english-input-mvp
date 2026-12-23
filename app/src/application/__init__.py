"""Application layer: use cases, ports, and study workflow orchestration.

This layer coordinates domain objects through abstract ports/interfaces and
must not depend on FastAPI, Starlette, Pydantic, HTTP clients, or concrete
infrastructure/presentation implementations.
"""
