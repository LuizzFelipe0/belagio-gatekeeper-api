"""Business rules for application catalog operations."""

from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from belagio_gatekeeper_api.apps.models import App
from belagio_gatekeeper_api.apps.repository import AppRepository
from belagio_gatekeeper_api.apps.schemas import AppCreate, AppUpdate
from belagio_gatekeeper_api.exceptions import ConflictError, ResourceNotFoundError


class AppService:
    def __init__(self, session: Session) -> None:
        self.session = session
        self.repository = AppRepository(session)

    def list_apps(self) -> list[App]:
        return self.repository.list()

    def create_app(self, data: AppCreate) -> App:
        if self.repository.get_by_slug(data.slug) is not None:
            raise ConflictError("An app with this slug already exists")
        app = self.repository.add(App(**data.model_dump()))
        self.session.commit()
        self.session.refresh(app)
        return app

    def update_app(self, app_id: UUID, data: AppUpdate) -> App:
        app = self._get_app(app_id)
        for field, value in data.model_dump(exclude_unset=True).items():
            setattr(app, field, value)
        self.session.commit()
        self.session.refresh(app)
        return app

    def delete_app(self, app_id: UUID) -> None:
        app = self._get_app(app_id)
        if app.licenses:
            raise ConflictError(
                "Apps with issued licenses cannot be deleted; deactivate the app instead"
            )
        self.repository.delete(app)
        try:
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            raise ConflictError("App cannot be deleted") from exc

    def _get_app(self, app_id: UUID) -> App:
        app = self.repository.get(app_id)
        if app is None:
            raise ResourceNotFoundError("App not found")
        return app
