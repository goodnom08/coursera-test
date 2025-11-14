# Digital Signature Platform

This project implements an end-to-end workflow for managing consent document templates, collecting guardian signatures, embedding them into PDFs, and dispatching the final documents.

## Features
- **Admin UI** to upload templates, define signature field metadata, and launch signature sessions.
- **REST APIs** for template creation, session lifecycle management, and session retrieval.
- **Guardian signing flow** with drawing canvas, document preview, and visual signature field overlays.
- **PDF processing** that places captured signatures into configured coordinates using PyMuPDF.
- **Communication logging** that records outbound notifications such as invitation emails and dispatch messages.
- **Audit logging & security** with HTTPS enforcement, token expiration policies, and immutable activity records.
- **Automated tests** covering the happy path from template upload to signed document generation.

## Getting Started
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Initialize the application database:
   ```bash
   flask --app run.py init-db
   ```
3. Run the development server:
   ```bash
   flask --app run.py run --debug
   ```
4. Access the admin console at `https://localhost:5000/admin` (configure TLS when deploying) to upload templates and create signature sessions.

## Running Tests
```bash
pytest
```

## Configuration
Environment variables:
- `SECRET_KEY` – Flask session secret.
- `DATABASE_URL` – SQLAlchemy database URI (defaults to SQLite).
- `UPLOAD_FOLDER` – Root path for uploaded assets.
- `TOKEN_EXPIRATION_MINUTES` – Lifetime for guardian access tokens.
- `ENFORCE_HTTPS` – Enforce HTTPS-only access (default `true`).

All upload directories are created automatically at runtime.
