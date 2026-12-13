"""Operator endpoints for managing Belagio apps."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from belagio_gatekeeper_api.apps.schemas import AppCreate, AppRead, AppUpdate
from belagio_gatekeeper_api.apps.service import AppService
from belagio_gatekeeper_api.core.security import bearer_scheme, require_admin
from belagio_gatekeeper_api.database import get_session

router = APIRouter(prefix="/admin/apps", tags=["Apps"])
AdminCredentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)]
DatabaseSession = Annotated[Session, Depends(get_session)]


@router.get("", response_model=list[AppRead])
def list_apps(credentials: AdminCredentials, session: DatabaseSession) -> list[AppRead]:
    require_admin(credentials)
    return AppService(session).list_apps()


@router.post("", response_model=AppRead, status_code=status.HTTP_201_CREATED)
def create_app(data: AppCreate, credentials: AdminCredentials, session: DatabaseSession) -> AppRead:
    require_admin(credentials)
    return AppService(session).create_app(data)


@router.patch("/{app_id}", response_model=AppRead)
def update_app(
    app_id: UUID, data: AppUpdate, credentials: AdminCredentials, session: DatabaseSession
) -> AppRead:
    require_admin(credentials)
    return AppService(session).update_app(app_id, data)


@router.delete("/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_app(app_id: UUID, credentials: AdminCredentials, session: DatabaseSession) -> Response:
    require_admin(credentials)
    AppService(session).delete_app(app_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
