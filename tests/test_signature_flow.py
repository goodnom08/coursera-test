import base64
import json

from app.models import DocumentTemplate, SignatureSession


def test_create_template_and_session(client, app, sample_pdf, signature_image_base64):
    metadata = {
        "signature_fields": [
            {"label": "Guardian", "page": 0, "x": 0.2, "y": 0.6, "width": 0.3, "height": 0.1}
        ]
    }

    with open(sample_pdf, "rb") as f:
        file_data = base64.b64encode(f.read()).decode()

    response = client.post(
        "/api/templates",
        data=json.dumps(
            {
                "name": "Consent Form",
                "description": "Sample",
                "metadata": metadata,
                "file_data": file_data,
                "file_name": "sample.pdf",
            }
        ),
        content_type="application/json",
    )
    assert response.status_code == 201
    template_id = response.json["id"]

    response = client.post(
        "/api/signature-sessions",
        data=json.dumps(
            {
                "template_id": template_id,
                "guardian_name": "Jane Doe",
                "guardian_email": "jane@example.com",
            }
        ),
        content_type="application/json",
    )
    assert response.status_code == 201
    token = response.json["token"]

    response = client.get(f"/api/signature-sessions/{token}")
    assert response.status_code == 200
    assert response.json["guardian_name"] == "Jane Doe"
    assert len(response.json["fields"]) == 1

    response = client.post(
        f"/sign/{token}",
        data=json.dumps({"signature_image": signature_image_base64}),
        content_type="application/json",
    )
    assert response.status_code == 200
    assert response.json["status"] == "completed"

    with app.app_context():
        session = SignatureSession.query.filter_by(access_token=token).first()
        assert session.status == "completed"
        assert session.signed_document_path is not None
        assert len(session.communications) == 2  # initial notification + dispatch
        assert len(session.audit_logs) >= 2

        template = DocumentTemplate.query.filter_by(id=template_id).first()
        assert template.signature_fields[0].label == "Guardian"
