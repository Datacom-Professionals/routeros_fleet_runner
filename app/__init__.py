"""RouterOS Fleet Runner application factory."""

from __future__ import annotations

from flask import Flask
from flask_login import current_user
from werkzeug.middleware.proxy_fix import ProxyFix

from app.extensions import csrf, db, login_manager
from app.logging import configure_logging
from config.settings import Config
from database.inventory import InventoryRepository
from models import User
from transports.ssh import clean_terminal_output


def create_app(config_object: type[Config] = Config) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_object(config_object)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_prefix=1)
    if not app.config.get("TESTING"):
        config_object.validate()
        configure_logging(app.config["LOG_DIR"], app.config["LOG_LEVEL"])

    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message_category = "warning"

    app.extensions["inventory_repository"] = InventoryRepository(
        app.config["INVENTORY_DATABASE_URL"],
        app.config["INVENTORY_TABLE"],
        app.config["INVENTORY_COLUMNS"],
    )

    from app.routes.auth import auth_bp
    from app.routes.main import main_bp
    from app.routes.users import users_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)
    app.register_blueprint(users_bp)
    app.jinja_env.filters["terminal_clean"] = clean_terminal_output

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        return db.session.get(User, int(user_id))

    @app.context_processor
    def common_context() -> dict[str, object]:
        return {"current_user": current_user}

    return app
