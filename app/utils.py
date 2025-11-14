import base64
import io
import os
from datetime import datetime
from uuid import uuid4

import fitz
from flask import current_app

from .models import AuditLog, SignatureField, SignatureSession, db


def generate_token() -> str:
    return uuid4().hex


def decode_signature_image(signature_image: str) -> bytes:
    if signature_image.startswith("data:image"):
        header, encoded = signature_image.split(",", 1)
    else:
        encoded = signature_image
    try:
        return base64.b64decode(encoded)
    except (ValueError, base64.binascii.Error) as exc:
        raise ValueError("Invalid signature image encoding") from exc


def make_signed_pdf(session: SignatureSession, signature_image: str) -> str:
    if not session.template:
        raise ValueError("Missing template for session")

    signature_bytes = decode_signature_image(signature_image)
    signature_stream = io.BytesIO(signature_bytes)

    template_path = session.template.file_path
    if not os.path.exists(template_path):
        raise ValueError("Template file not found")

    doc = fitz.open(template_path)
    fields: list[SignatureField] = session.template.signature_fields
    if not fields:
        raise ValueError("Template has no signature fields configured")

    for field in fields:
        page = doc.load_page(field.page)
        rect = page.rect
        x0 = rect.x0 + rect.width * field.x
        y0 = rect.y0 + rect.height * field.y
        x1 = x0 + rect.width * field.width
        y1 = y0 + rect.height * field.height
        page.insert_image(fitz.Rect(x0, y0, x1, y1), stream=signature_stream.getvalue())

    signed_folder = current_app.config["SIGNED_DOCUMENT_FOLDER"]
    os.makedirs(signed_folder, exist_ok=True)
    signed_path = os.path.join(
        signed_folder,
        f"signed_{session.id}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.pdf",
    )
    doc.save(signed_path)
    doc.close()

    signature_file_path = os.path.join(
        current_app.config["SIGNATURE_UPLOAD_FOLDER"],
        f"signature_{session.id}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}.png",
    )
    with open(signature_file_path, "wb") as signature_file:
        signature_file.write(signature_bytes)

    session.audit_logs.append(
        AuditLog(
            session=session,
            action="signature_applied",
            metadata_payload={"signature_file": signature_file_path, "signed_document": signed_path},
        )
    )
    db.session.add(session)
    db.session.commit()

    return signed_path


def record_audit_event(action: str, metadata: dict | None = None, session: SignatureSession | None = None) -> None:
    audit = AuditLog(action=action, metadata_payload=metadata or {})
    if session:
        audit.session = session
    db.session.add(audit)
    db.session.commit()

