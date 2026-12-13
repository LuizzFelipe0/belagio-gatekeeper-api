"""FastAPI application composition root."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from belagio_gatekeeper_api.apps.routes import router as apps_router
from belagio_gatekeeper_api.core.config import get_settings
from belagio_gatekeeper_api.exceptions import (
    ConflictError,
    InvalidLicenseError,
    ResourceNotFoundError,
)
from belagio_gatekeeper_api.licenses.routes import admin_router, client_router

app = FastAPI(
    title=get_settings().app_name,
    description="Manual application license issuance, activation, and validation.",
)
app.include_router(apps_router)
app.include_router(admin_router)
app.include_router(client_router)


@app.get("/health", tags=["Health"], summary="Check service health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.exception_handler(ResourceNotFoundError)
async def not_found_handler(_: Request, exc: ResourceNotFoundError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)})


@app.exception_handler(ConflictError)
async def conflict_handler(_: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc)})


@app.exception_handler(InvalidLicenseError)
async def invalid_license_handler(_: Request, exc: InvalidLicenseError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_400_BAD_REQUEST, content={"detail": str(exc)})
