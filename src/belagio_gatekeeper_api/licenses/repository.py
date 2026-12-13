"""Database queries for license operations."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from belagio_gatekeeper_api.licenses.models import License


class LicenseRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list(self, app_id: UUID | None = None) -> list[License]:
        query = select(License).order_by(License.issued_at.desc())
        if app_id is not None:
            query = query.where(License.app_id == app_id)
        return list(self.session.scalars(query))

    def get(self, license_id: UUID) -> License | None:
        return self.session.get(License, license_id)

    def get_by_code_hash(self, code_hash: str, *, lock: bool = False) -> License | None:
        query = select(License).where(License.code_hash == code_hash)
        if lock:
            query = query.with_for_update()
        return self.session.scalar(query)

    def add(self, license: License) -> License:
        self.session.add(license)
        self.session.flush()
        return license
