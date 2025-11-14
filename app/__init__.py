import os

import click
from flask import Flask, abort, redirect, request, url_for
from flask_migrate import Migrate

from .config import Config, config_by_name, ensure_directories
from .models import AuditLog, CommunicationLog, DocumentTemplate, SignatureSession, db

migrate = Migrate()


def create_app(config_name: str | None = None):
    config_name = config_name or os.environ.get("FLASK_ENV", "default")
    app = Flask(__name__, instance_relative_config=True, static_folder="static", template_folder="templates")
    app.config.from_object(config_by_name.get(config_name, Config))

    os.makedirs(app.instance_path, exist_ok=True)
    ensure_directories(app)

    db.init_app(app)
    migrate.init_app(app, db)

    from .routes import admin_bp, api_bp, signing_bp

    app.register_blueprint(admin_bp)
    app.register_blueprint(api_bp, url_prefix="/api")
    app.register_blueprint(signing_bp)

    @app.before_request
    def enforce_https():
        if app.config.get("SECURITY_ENFORCE_HTTPS"):
            if not request.is_secure and request.headers.get("X-Forwarded-Proto", "http") != "https":
                abort(403, description="HTTPS is required")

    @app.after_request
    def add_security_headers(response):
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; script-src 'self'; style-src 'self' 'unsafe-inline'"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    @app.shell_context_processor
    def make_shell_context():
        return {
            "db": db,
            "DocumentTemplate": DocumentTemplate,
            "SignatureSession": SignatureSession,
            "CommunicationLog": CommunicationLog,
            "AuditLog": AuditLog,
        }

    @app.route("/")
    def index():
        return redirect(url_for("admin.dashboard"))

    @app.cli.command("init-db")
    def init_db_command():
        with app.app_context():
            db.create_all()
        click.echo("Initialized the database.")

    return app


__all__ = ["create_app", "db", "migrate"]
