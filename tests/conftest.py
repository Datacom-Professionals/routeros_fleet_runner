"""Shared isolated test fixtures."""

from __future__ import annotations

import pytest
from sqlalchemy.pool import StaticPool

from app import create_app
from app.extensions import db
from config.settings import Config
from database.inventory import Router, RouterCredentials
from models import User


class TestConfig(Config):
    TESTING = True
    SECRET_KEY = "test-secret"
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_ENGINE_OPTIONS = {
        "poolclass": StaticPool,
        "connect_args": {"check_same_thread": False},
    }
    INVENTORY_DATABASE_URL = "sqlite://"
    INVENTORY_TABLE = "hostlist"
    INVENTORY_COLUMNS = {
        "id": "id", "owner": "owner", "hostname": "hostname",
        "ip": "ip_address", "username": "username", "password": "password",
    }
    SESSION_COOKIE_SECURE = False
    WTF_CSRF_ENABLED = False
    TRUSTED_HOSTS = []
    WORKER_POLL_SECONDS = 0.01
    WORKER_STALE_SECONDS = 60
    SSH_HOST_KEY_POLICY = "reject"


class FakeInventory:
    routers = [
        Router("1", "MSP A", "edge-1", "192.0.2.1", "admin"),
        Router("2", "MSP B", "edge-2", "192.0.2.2", "admin"),
    ]

    def list_routers(self):
        return self.routers

    def get_routers(self, ids):
        selected = set(ids)
        return [router for router in self.routers if router.id in selected]

    def get_credentials(self, router_id):
        router = next((item for item in self.routers if item.id == router_id), None)
        if not router:
            return None
        return RouterCredentials(router.id, router.hostname, router.ip, router.username, "secret")


@pytest.fixture()
def app():
    application = create_app(TestConfig)
    application.extensions["inventory_repository"] = FakeInventory()
    with application.app_context():
        db.create_all()
        user = User(username="operator")
        user.set_password("long-test-password")
        db.session.add(user)
        db.session.commit()
    yield application
    with application.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def user_id(app):
    with app.app_context():
        return User.query.filter_by(username="operator").one().id
