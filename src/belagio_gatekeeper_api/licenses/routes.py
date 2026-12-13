"""Operator and client endpoints for license lifecycle operations."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from belagio_gatekeeper_api.core.security import bearer_scheme, require_admin
from belagio_gatekeeper_api.database import get_session
from belagio_gatekeeper_api.licenses.schemas import (
    LicenseCancel,
    LicenseEntitlement,
    LicenseIssue,
    LicenseIssued,
    LicenseRead,
    LicenseRedemption,
    LicenseValidation,
)
from belagio_gatekeeper_api.licenses.service import LicenseService

admin_router = APIRouter(prefix="/admin/licenses", tags=["License administration"])
client_router = APIRouter(prefix="/licenses", tags=["License activation"])
AdminCredentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]
DatabaseSession = Annotated[Session, Depends(get_session)]


@admin_router.get("", response_model=list[LicenseRead])
def list_licenses(
    credentials: AdminCredentials, session: DatabaseSession, app_id: UUID | None = None
) -> list[LicenseRead]:
    require_admin(credentials)
    return LicenseService(session).list_licenses(app_id)


@admin_router.post("", response_model=LicenseIssued, status_code=status.HTTP_201_CREATED)
def issue_license(
    data: LicenseIssue, credentials: AdminCredentials, session: DatabaseSession
) -> LicenseIssued:
    require_admin(credentials)
    license, code = LicenseService(session).issue(data)
    read_model = LicenseRead.model_validate(license)
    return LicenseIssued.model_validate({**read_model.model_dump(), "code": code})


@admin_router.post("/{license_id}/cancel", response_model=LicenseRead)
def cancel_license(
    license_id: UUID,
    data: LicenseCancel,
    credentials: AdminCredentials,
    session: DatabaseSession,
) -> LicenseRead:
    require_admin(credentials)
    return LicenseService(session).cancel(license_id, data.reason)


@client_router.post("/redeem", response_model=LicenseEntitlement)
def redeem_license(data: LicenseRedemption, session: DatabaseSession) -> LicenseEntitlement:
    return LicenseService(session).redeem(data.code, data.app_slug, data.device_id)


@client_router.post("/validate", response_model=LicenseEntitlement)
def validate_license(data: LicenseValidation, session: DatabaseSession) -> LicenseEntitlement:
    return LicenseService(session).validate(data.code, data.app_slug, data.device_id)
