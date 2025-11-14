from datetime import datetime, timedelta
from uuid import uuid4

from flask import current_app
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.dialects.sqlite import JSON


db = SQLAlchemy()


class AuditMixin:
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class DocumentTemplate(db.Model, AuditMixin):
    __tablename__ = "document_templates"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text, nullable=True)
    file_path = db.Column(db.String(512), nullable=False)
    metadata_payload = db.Column(JSON, nullable=False, default=dict)
    is_active = db.Column(db.Boolean, default=True)

    signature_fields = db.relationship("SignatureField", backref="template", cascade="all, delete-orphan")


class SignatureField(db.Model, AuditMixin):
    __tablename__ = "signature_fields"

    id = db.Column(db.Integer, primary_key=True)
    template_id = db.Column(db.Integer, db.ForeignKey("document_templates.id"), nullable=False)
    label = db.Column(db.String(128), nullable=False)
    page = db.Column(db.Integer, nullable=False)
    x = db.Column(db.Float, nullable=False)
    y = db.Column(db.Float, nullable=False)
    width = db.Column(db.Float, nullable=False)
    height = db.Column(db.Float, nullable=False)


class SignatureSession(db.Model, AuditMixin):
    __tablename__ = "signature_sessions"

    id = db.Column(db.Integer, primary_key=True)
    template_id = db.Column(db.Integer, db.ForeignKey("document_templates.id"), nullable=False)
    guardian_name = db.Column(db.String(255), nullable=False)
    guardian_email = db.Column(db.String(255), nullable=False)
    access_token = db.Column(db.String(64), unique=True, nullable=False, default=lambda: uuid4().hex)
    expires_at = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(32), default="pending")
    signed_document_path = db.Column(db.String(512))

    template = db.relationship("DocumentTemplate")
    communications = db.relationship("CommunicationLog", backref="session", cascade="all, delete-orphan")
    audit_logs = db.relationship("AuditLog", backref="session", cascade="all, delete-orphan")

    def is_expired(self):
        return datetime.utcnow() > self.expires_at

    def mark_completed(self, document_path: str):
        self.status = "completed"
        self.signed_document_path = document_path
        self.audit_logs.append(
            AuditLog(action="sign_completed", metadata_payload={"document_path": document_path})
        )


class CommunicationLog(db.Model, AuditMixin):
    __tablename__ = "communication_logs"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("signature_sessions.id"), nullable=False)
    channel = db.Column(db.String(64), nullable=False)
    recipient = db.Column(db.String(255), nullable=False)
    message = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(32), default="sent")


class AuditLog(db.Model, AuditMixin):
    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    session_id = db.Column(db.Integer, db.ForeignKey("signature_sessions.id"), nullable=True)
    action = db.Column(db.String(255), nullable=False)
    metadata_payload = db.Column(JSON, nullable=False, default=dict)


def create_token_expiration():
    lifetime = current_app.config.get("SESSION_LIFETIME", timedelta(minutes=60))
    return datetime.utcnow() + lifetime


__all__ = [
    "db",
    "DocumentTemplate",
    "SignatureField",
    "SignatureSession",
    "CommunicationLog",
    "AuditLog",
    "create_token_expiration",
]
