"""Administrator-only user management tests."""

from app.extensions import db
from models import User


def login_session(client, user_id: int) -> None:
    with client.session_transaction() as session:
        session["_user_id"] = str(user_id)
        session["_fresh"] = True


def test_administrator_can_create_user(app, client, user_id):
    with app.app_context():
        admin = db.session.get(User, user_id)
        admin.is_admin = True
        db.session.commit()
    login_session(client, user_id)

    response = client.post(
        "/users/new",
        data={
            "username": "new-operator",
            "password": "short",
            "password_confirmation": "short",
        },
    )
    assert response.status_code == 302
    with app.app_context():
        user = User.query.filter_by(username="new-operator").one()
        assert user.check_password("short")
        assert not user.is_admin


def test_operator_cannot_manage_users(app, client, user_id):
    login_session(client, user_id)
    assert client.get("/users/").status_code == 403


def test_administrator_cannot_demote_self(app, client, user_id):
    with app.app_context():
        admin = db.session.get(User, user_id)
        admin.is_admin = True
        db.session.commit()
    login_session(client, user_id)

    response = client.post(f"/users/{user_id}/edit", data={"is_active": "on"})
    assert response.status_code == 200
    with app.app_context():
        assert db.session.get(User, user_id).is_admin


def test_forwarded_prefix_is_used_for_generated_urls(client):
    response = client.get(
        "/login",
        headers={"X-Forwarded-Prefix": "/fleetrunner", "X-Forwarded-Proto": "http"},
    )
    assert response.status_code == 200
    assert b'/fleetrunner/static/css/app.css' in response.data
    assert b'/fleetrunner/login' not in response.data  # Login form posts to current prefixed URL.
