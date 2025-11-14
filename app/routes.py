import base64
import io
import json
import os
from datetime import datetime
from typing import Any

from email_validator import EmailNotValidError, validate_email
from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from .models import (
    AuditLog,
    CommunicationLog,
    DocumentTemplate,
    SignatureField,
    SignatureSession,
    create_token_expiration,
    db,
)
from .utils import generate_token, make_signed_pdf, record_audit_event

admin_bp = Blueprint("admin", __name__, template_folder="templates")
api_bp = Blueprint("api", __name__)
signing_bp = Blueprint("signing", __name__, template_folder="templates")


@admin_bp.route("/admin")
def dashboard():
    templates = DocumentTemplate.query.order_by(DocumentTemplate.created_at.desc()).all()
    sessions = SignatureSession.query.order_by(SignatureSession.created_at.desc()).limit(10).all()
    return render_template("admin/dashboard.html", templates=templates, sessions=sessions)


@admin_bp.route("/admin/templates", methods=["GET", "POST"])
def manage_templates():
    if request.method == "POST":
        name = request.form.get("name")
        description = request.form.get("description")
        metadata_raw = request.form.get("metadata")
        file = request.files.get("file")
        if not all([name, file]):
            flash("Name and file are required", "danger")
            return redirect(url_for("admin.manage_templates"))

        try:
            metadata = json.loads(metadata_raw) if metadata_raw else {}
        except json.JSONDecodeError:
            flash("Invalid metadata JSON", "danger")
            return redirect(url_for("admin.manage_templates"))

        template = _persist_template(name, description, metadata, file)
        record_audit_event("template_created", {"template_id": template.id})
        flash("Template uploaded successfully", "success")
        return redirect(url_for("admin.manage_templates"))

    templates = DocumentTemplate.query.order_by(DocumentTemplate.created_at.desc()).all()
    return render_template("admin/templates.html", templates=templates)


@admin_bp.route("/admin/templates/<int:template_id>/preview")
def template_preview(template_id: int):
    template = DocumentTemplate.query.filter_by(id=template_id).first()
    if template is None:
        abort(404)
    return send_file(template.file_path, download_name=os.path.basename(template.file_path))


@admin_bp.route("/admin/sessions", methods=["POST"])
def create_signature_session_admin():
    template_id = request.form.get("template_id")
    guardian_name = request.form.get("guardian_name")
    guardian_email = request.form.get("guardian_email")

    try:
        validate_email(guardian_email)
    except EmailNotValidError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("admin.dashboard"))

    session = _create_signature_session(int(template_id), guardian_name, guardian_email)
    flash("Signature session created", "success")
    return redirect(url_for("admin.dashboard"))


@api_bp.route("/templates", methods=["POST"])
def api_create_template():
    data = request.get_json() or {}
    name = data.get("name")
    description = data.get("description")
    metadata = data.get("metadata", {})
    file_data = data.get("file_data")
    file_name = data.get("file_name", "template.pdf")

    if not (name and file_data):
        return jsonify({"error": "Name and file_data are required"}), 400

    file_bytes = base64.b64decode(file_data)
    file = FileStorage(stream=io.BytesIO(file_bytes), filename=file_name, content_type="application/pdf")
    template = _persist_template(name, description, metadata, file)
    record_audit_event("template_created", {"template_id": template.id, "channel": "api"})

    return jsonify({"id": template.id, "name": template.name}), 201


@api_bp.route("/signature-sessions", methods=["POST"])
def api_create_signature_session():
    data = request.get_json() or {}
    template_id = data.get("template_id")
    guardian_name = data.get("guardian_name")
    guardian_email = data.get("guardian_email")

    if not all([template_id, guardian_name, guardian_email]):
        return jsonify({"error": "template_id, guardian_name, guardian_email are required"}), 400

    try:
        validate_email(guardian_email)
    except EmailNotValidError as exc:
        return jsonify({"error": str(exc)}), 400

    session = _create_signature_session(template_id, guardian_name, guardian_email)

    return jsonify(
        {
            "id": session.id,
            "token": session.access_token,
            "expires_at": session.expires_at.isoformat(),
            "sign_url": url_for("signing.sign_document", token=session.access_token, _external=True),
        }
    ), 201


@api_bp.route("/signature-sessions/<token>")
def api_get_session(token: str):
    session = SignatureSession.query.filter_by(access_token=token).first_or_404()
    if session.is_expired():
        return jsonify({"error": "Session expired"}), 410
    template = session.template
    fields = [
        {
            "id": field.id,
            "label": field.label,
            "page": field.page,
            "x": field.x,
            "y": field.y,
            "width": field.width,
            "height": field.height,
        }
        for field in template.signature_fields
    ]
    return jsonify(
        {
            "guardian_name": session.guardian_name,
            "template": {"id": template.id, "name": template.name},
            "fields": fields,
        }
    )


@signing_bp.route("/sign/<token>")
def sign_document(token: str):
    session = SignatureSession.query.filter_by(access_token=token).first_or_404()
    if session.is_expired():
        return render_template("signing/expired.html"), 410
    return render_template("signing/sign.html", session=session)


@signing_bp.route("/sign/<token>", methods=["POST"])
def submit_signature(token: str):
    session = SignatureSession.query.filter_by(access_token=token).first_or_404()
    if session.is_expired():
        return jsonify({"error": "Session expired"}), 410

    data = request.get_json() or {}
    signature_image = data.get("signature_image")
    if not signature_image:
        return jsonify({"error": "Signature image is required"}), 400

    try:
        signed_path = make_signed_pdf(session, signature_image)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    session.mark_completed(signed_path)
    db.session.commit()
    _dispatch_signed_document(session)

    return jsonify({"status": "completed", "signed_document": signed_path})


def _persist_template(name: str, description: str | None, metadata: dict[str, Any], file: FileStorage) -> DocumentTemplate:
    filename = secure_filename(file.filename or "template.pdf")
    folder = current_app.config["TEMPLATE_UPLOAD_FOLDER"]
    os.makedirs(folder, exist_ok=True)
    file_path = os.path.join(folder, f"{datetime.utcnow().timestamp()}_{filename}")
    file.save(file_path)

    template = DocumentTemplate(name=name, description=description, file_path=file_path, metadata_payload=metadata)
    db.session.add(template)
    db.session.flush()

    fields_data = metadata.get("signature_fields", [])
    for field in fields_data:
        signature_field = SignatureField(
            template=template,
            label=field.get("label", "Signature"),
            page=field.get("page", 0),
            x=field.get("x", 0.1),
            y=field.get("y", 0.1),
            width=field.get("width", 0.2),
            height=field.get("height", 0.1),
        )
        db.session.add(signature_field)

    db.session.commit()
    return template


def _create_signature_session(template_id: int, guardian_name: str, guardian_email: str) -> SignatureSession:
    template = DocumentTemplate.query.filter_by(id=template_id).first()
    if template is None:
        abort(404)
    session = SignatureSession(
        template=template,
        guardian_name=guardian_name,
        guardian_email=guardian_email,
        access_token=generate_token(),
        expires_at=create_token_expiration(),
    )
    db.session.add(session)
    db.session.flush()

    sign_url = url_for("signing.sign_document", token=session.access_token, _external=True)
    message = f"Please sign the document: {sign_url}"
    comm = CommunicationLog(session=session, channel="email", recipient=guardian_email, message=message)
    db.session.add(comm)
    session.audit_logs.append(
        AuditLog(action="session_created", metadata_payload={"guardian_email": guardian_email})
    )
    db.session.commit()
    return session


def _dispatch_signed_document(session: SignatureSession) -> None:
    if not session.signed_document_path:
        return
    message = f"Signed document available at {session.signed_document_path}"
    comm = CommunicationLog(session=session, channel="email", recipient=session.guardian_email, message=message)
    db.session.add(comm)
    session.audit_logs.append(
        AuditLog(
            action="document_dispatched",
            metadata_payload={"recipient": session.guardian_email, "channel": "email"},
        )
    )
    db.session.commit()

