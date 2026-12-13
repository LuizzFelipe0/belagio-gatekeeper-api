"""Database queries for application catalog operations."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from belagio_gatekeeper_api.apps.models import App


class AppRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list(self) -> list[App]:
        return list(self.session.scalars(select(App).order_by(App.name)))

    def get(self, app_id: UUID) -> App | None:
        return self.session.get(App, app_id)

    def get_by_slug(self, slug: str) -> App | None:
        return self.session.scalar(select(App).where(App.slug == slug))

    def add(self, app: App) -> App:
        self.session.add(app)
        self.session.flush()
        return app

    def delete(self, app: App) -> None:
        self.session.delete(app)
