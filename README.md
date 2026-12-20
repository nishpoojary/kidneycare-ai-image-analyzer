# KidneyCare AI — CT Image Analyzer

KidneyCare AI is a research and educational application for kidney CT image
screening and classification. It includes a React/Vite frontend and a FastAPI
backend with image validation, a TensorFlow classifier, medical-report OCR, and
retrieval of educational medical information.

The rule-based image validator is a technical screening heuristic. It does not
confirm kidney anatomy, establish a diagnosis, or guarantee classifier accuracy.

## Repository contents

- `frontend/` — React and Vite application.
- `backend/` — FastAPI API, validation, classification, OCR, and retrieval code.
- `documentation/` — Aggregate model evaluation reports.

## Local files not included in Git

- Create `backend/.env` from `backend/.env.example`. Set a real database URL and
  generate a strong `JWT_SECRET_KEY` (at least 32 characters).
- The classifier weights and class mapping must be placed at
  `trained_models/classifier/`. Model files are excluded because they are large.
- Downloaded medical article text and the derived retrieval index are excluded.
  Review source terms before downloading; then run the backend RAG download and
  index-building scripts locally if that feature is needed.
- Uploads, generated reports, local databases, logs, dependency folders, and
  temporary editor backups are ignored.

## Frontend

From `frontend/`, install packages with `npm ci`, then run `npm run dev`.
Use `npm run build` to create a production build.

## Backend

Run the API from `backend/` with `uvicorn app.main:app --host 127.0.0.1 --port 8000`.
The backend requires its Python dependencies, configured environment, and
classifier files before startup.

Run backend tests from `backend/` with `python -m pytest -q`.
