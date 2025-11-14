import os
from datetime import timedelta


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{os.path.join(os.path.dirname(__file__), '..', 'instance', 'app.db')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    UPLOAD_FOLDER = os.environ.get(
        "UPLOAD_FOLDER",
        os.path.join(os.path.dirname(__file__), "uploads")
    )
    TEMPLATE_UPLOAD_FOLDER = os.path.join(UPLOAD_FOLDER, "templates")
    SIGNATURE_UPLOAD_FOLDER = os.path.join(UPLOAD_FOLDER, "signatures")
    SIGNED_DOCUMENT_FOLDER = os.path.join(UPLOAD_FOLDER, "signed_documents")
    TOKEN_EXPIRATION_MINUTES = int(os.environ.get("TOKEN_EXPIRATION_MINUTES", "60"))
    SESSION_LIFETIME = timedelta(minutes=TOKEN_EXPIRATION_MINUTES)
    PREFERRED_URL_SCHEME = os.environ.get("PREFERRED_URL_SCHEME", "https")
    SERVER_NAME = os.environ.get("SERVER_NAME")
    SECURITY_ENFORCE_HTTPS = os.environ.get("ENFORCE_HTTPS", "true").lower() == "true"


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
    SECURITY_ENFORCE_HTTPS = False


config_by_name = {
    "default": Config,
    "testing": TestConfig,
}


def ensure_directories(app):
    os.makedirs(app.config["TEMPLATE_UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["SIGNATURE_UPLOAD_FOLDER"], exist_ok=True)
    os.makedirs(app.config["SIGNED_DOCUMENT_FOLDER"], exist_ok=True)

