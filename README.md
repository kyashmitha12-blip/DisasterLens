# DisasterLens AI

Uncertainty-aware flood assessment and emergency response decision support, piloted for Chennai.

## Project state

Phase 1 and Phase 2 remain implemented and verified. Milestone 3 adds decoded media validation, an asynchronous CPU inference worker, result APIs and review UI. The official YOLO26n weights are present in the local ignored `backend/models/` folder. A direct model smoke test passed; the complete upload-to-database processing workflow still needs live verification. See [PROJECT_STATUS.md](PROJECT_STATUS.md), [TASKS.md](TASKS.md) and [TESTING.md](TESTING.md) for details.

## Architecture

- `frontend/`: React, TypeScript, Vite, Tailwind CSS and Lucide.
- `backend/app/`: FastAPI routes and services, Pydantic API contracts, SQLAlchemy models, and SQLite configuration.
- `backend/var/uploads/`: default private file storage, outside the frontend public directory. Set `UPLOAD_DIR` to change it.
- SQLite is the default local database. Set `DATABASE_URL` to a PostgreSQL SQLAlchemy URL for a hosted database.
- `MAX_UPLOAD_MB` sets the server-side upload limit (default: 100 MB).
- Uploads accept JPG, JPEG, PNG and MP4 files. The API checks extension, signature, size and decodability, then assigns a UUID-based file ID and creates an analysis job.
- Milestone 3 uses the configurable `YOLO_MODEL_PATH` (default `./models/yolo26n.pt`) and one CPU worker. Video is sampled at a configurable interval and duration limit. Outputs are limited to COCO common-object detections; this model does not identify floodwater or building damage.

## Run locally

Requirements: Node.js 20+ and Python 3.11+.

1. Create `backend/.env` from `.env.example` and adjust values if needed. The default upload directory is resolved from the backend working directory.
2. In a backend terminal, create and activate a virtual environment, then install the Phase 1/2 packages:

   ```powershell
   cd backend
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements-phase3.txt
   uvicorn app.main:app --reload
   ```

   If `py` resolves to a Windows app execution alias, create the environment with the installed Python executable instead:

   ```powershell
   & "$env:LOCALAPPDATA\Programs\Python\Python312\python.exe" -m venv .venv
   ```

   `requirements-phase2.txt` installs only the API and test packages. `requirements-phase3.txt` adds Pillow and the headless OpenCV/Ultralytics inference runtime. The official YOLO26n weights are a separate ignored file under `backend/models/`; set `YOLO_MODEL_PATH` if storing the weights elsewhere. Upload jobs fail clearly if the configured weight file is missing.

3. In another terminal, install and start the frontend:

   ```powershell
   cd frontend
   npm install
   npm run dev
   ```

The API is available at `http://localhost:8000` and its OpenAPI page at `/docs`. Vite proxies `/api` requests to the API.

## Upload API

- `GET /api/uploads` lists saved files and returns the configured size limit and supported extensions.
- `POST /api/uploads` accepts one multipart file in the `file` field.
- `GET /api/uploads/{file_id}` returns saved metadata and the associated job status.
- `GET /api/uploads/{file_id}/analysis` returns the job state, model scope, detections and annotated-output URL.
- `GET /api/uploads/{file_id}/analysis/annotated` serves the private annotated image output.

Files are written under the configured private upload directory using a generated ID, never the client filename. The original filename is stored as metadata. Locations remain unavailable unless a verified source is provided; no coordinates are invented. Jobs run asynchronously when local model weights are available. The pretrained model reports common COCO objects only; detections are not flood assessments or damage conclusions and require human review.

## Safety and data

Keep object detections separate from damage conclusions. Do not fabricate incident facts or coordinates. Preserve location provenance and the future NavIC-only positioning requirement; GPRS is not positioning. Public emergency alerts require an authorized human approval and publication step. This prototype is decision support, not an operational emergency service.

## Deployment

Deployment is not configured or verified. Before deployment, set an explicit `DATABASE_URL`, configure allowed frontend origins, provide persistent private upload storage, define model-weight acquisition, and add authentication. SQLite is suitable only for local development and single-instance trials.
