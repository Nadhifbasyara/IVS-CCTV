import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy.exc import IntegrityError

from app.models import Base, Role
from app.settings import load_settings


def test_username_unique_ignoring_case(make_user, make_store):
    store = make_store()
    make_user(store=store, username="Budi")
    with pytest.raises(IntegrityError):
        make_user(store=store, username="budi")


def test_superadmin_has_no_store(make_user, make_store):
    with pytest.raises(IntegrityError):
        make_user(role=Role.superadmin, store=make_store())


@pytest.mark.parametrize("role", [Role.admin, Role.employee])
def test_admin_needs_store(make_user, role):
    with pytest.raises(IntegrityError):
        make_user(role=role)


def test_camera_name_unique_per_store(make_camera, make_store):
    a, b = make_store(), make_store()
    assert make_camera(a, "Kasir").path == "cam-1"
    make_camera(b, "Kasir")
    with pytest.raises(IntegrityError):
        make_camera(a, "Kasir")


def test_models_match_migrations(engine):
    with engine.connect() as conn:
        assert compare_metadata(MigrationContext.configure(conn), Base.metadata) == []


def test_missing_setting_is_named(monkeypatch):
    monkeypatch.setenv("MEDIA_TOKEN", "")
    with pytest.raises(ValueError, match="MEDIA_TOKEN"):
        load_settings()
