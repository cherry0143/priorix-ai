from __future__ import annotations

from fastapi import APIRouter, Response

from app.api.deps import ContainerDep

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Is the server process running?")
def health(container: ContainerDep) -> dict:
    return {"status": "running", "app": container.settings.app_name, "time": container.clock.real_now()}


@router.get("/ready", summary="Readiness of the database and each model")
def ready(container: ContainerDep, response: Response) -> dict:
    """200 when usable (`ready` or `degraded`), 503 when the database is not usable."""
    report = container.readiness()
    if report["status"] == "not_ready":
        response.status_code = 503
    return report
