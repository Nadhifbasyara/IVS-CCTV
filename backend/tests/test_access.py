import pytest
from fastapi import HTTPException

from app.access import end_sessions, get_camera, get_store
from app.models import LoginSession, Role
from tests.helpers import login_as

MATRIX = [
    ("superadmin", False, False, 200),
    ("superadmin", False, True, 200),
    ("admin", True, False, 200),
    ("admin", True, True, 200),
    ("admin", False, False, 404),
    ("admin", False, True, 404),
    ("employee", True, False, 200),
    ("employee", True, True, 403),
    ("employee", False, False, 404),
    ("employee", False, True, 404),
]


def status_of(call):
    try:
        call()
    except HTTPException as error:
        return error.status_code
    return 200


@pytest.mark.parametrize("role, own, manage, expected", MATRIX)
def test_store_access_matrix(db, make_store, make_user, make_camera, role, own, manage, expected):
    store, other = make_store(), make_store()
    user = make_user(role=Role(role), store=None if role == "superadmin" else store)
    target = store if own else other
    camera = make_camera(target)
    assert status_of(lambda: get_store(db, user, target.id, manage=manage)) == expected
    assert status_of(lambda: get_camera(db, user, camera.id, manage=manage)) == expected


def test_missing_store_and_camera_are_404(db, make_user):
    user = make_user(role=Role.superadmin)
    assert status_of(lambda: get_store(db, user, 99, manage=False)) == 404
    assert status_of(lambda: get_camera(db, user, 99, manage=False)) == 404


def test_end_sessions_of_store_leaves_others(client, db, make_store, make_user):
    a, b = make_store(), make_store()
    login_as(client, db, make_user(store=a))
    login_as(client, db, make_user(store=a))
    login_as(client, db, make_user(store=b))
    assert len(end_sessions(db, store_id=a.id)) == 2
    assert db.query(LoginSession).count() == 1
