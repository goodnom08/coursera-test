import base64
import io
import os
import sys

import fitz
import pytest

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app import create_app, db
from app.config import TestConfig, ensure_directories


@pytest.fixture()
def app(tmp_path):
    class _Config(TestConfig):
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{tmp_path / 'test.db'}"
        UPLOAD_FOLDER = str(tmp_path / 'uploads')
        TEMPLATE_UPLOAD_FOLDER = str(tmp_path / 'uploads' / 'templates')
        SIGNATURE_UPLOAD_FOLDER = str(tmp_path / 'uploads' / 'signatures')
        SIGNED_DOCUMENT_FOLDER = str(tmp_path / 'uploads' / 'signed_documents')
        SECURITY_ENFORCE_HTTPS = False
        SERVER_NAME = 'localhost'

    test_app = create_app()
    test_app.config.from_object(_Config)
    ensure_directories(test_app)

    with test_app.app_context():
        db.drop_all()
        db.create_all()

    yield test_app

    with test_app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def sample_pdf(tmp_path):
    pdf_path = tmp_path / "sample.pdf"
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), "Test Document")
    doc.save(pdf_path)
    doc.close()
    return pdf_path


@pytest.fixture()
def signature_image_base64():
    # Create a simple black line image using PyMuPDF drawing
    doc = fitz.open()
    page = doc.new_page(width=200, height=50)
    shape = page.new_shape()
    shape.draw_line((10, 25), (190, 25))
    shape.finish(width=2, color=(0, 0, 0))
    shape.commit()
    pix = page.get_pixmap()
    image_bytes = pix.tobytes("png")
    doc.close()
    return "data:image/png;base64," + base64.b64encode(image_bytes).decode()
