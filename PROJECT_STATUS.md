# Project status

Updated: 2026-12-01

## Phase 1 — Foundation and dashboard

**Verified and preserved.** The existing responsive dashboard, FastAPI API, SQLAlchemy models and SQLite setup remain in place. Dashboard values come from stored records; no demonstration incident or metrics were added.

## Phase 2 — Upload and processing foundation

**Verified and preserved.** The upload workspace supports drag-and-drop and local preview for JPG, JPEG, PNG and MP4. Files are stored privately with unique IDs, metadata and one analysis job per file. The responsive dataset table and detail view remain available. Milestone 3 adds decoding validation before a file is accepted.

## Milestone 3 — Image and video analysis

**Implementation in progress; core checks passed, full application workflow not yet verified.** Added Pillow image decoding and pixel limits, OpenCV MP4 container/frame/duration checks, media metadata, a single-worker CPU analysis queue, job recovery and state reporting, YOLO26n inference, sampled video frame processing, persisted detections and private annotated outputs. The upload details view can display job progress, model scope, detections, timestamps and annotated output.

The official 5.5 MB YOLO26n weights are present locally at `backend/models/yolo26n.pt`; that path is ignored by Git. Direct CPU inference using those weights passed against the Ultralytics package's `bus.jpg` sample. This verifies the model loads and predicts objects. It does not verify a complete uploaded-file-to-database run through the live application.

The model is pretrained on COCO common-object classes. It is not a floodwater or building-damage model. Its labels are object detections only and do not establish flooding, damage or safety. Video analysis samples at a configurable interval (default 2 seconds), up to the configured frame cap (default 150), and creates an annotated contact sheet.

## Checks completed for Milestone 3

- Backend API tests: 16 passed, including decoded JPG/JPEG/PNG/MP4 uploads, unsupported type, empty/corrupt/mismatched files, invalid MP4, size limit, storage path protection and analysis metadata API.
- Frontend TypeScript check and Vite production build passed.
- Direct real-model CPU inference smoke test passed with the downloaded official weights.
- API tests stub the worker scheduler. A live upload-to-worker-to-persisted-detection workflow and live server startup against the project database still need verification.
- The backend test run reported one upstream Starlette deprecation warning about its httpx-based test client.

## Known limits and next work

- Verify a complete live upload → queued/processing/completed job → persisted detections → annotated image path.
- Exercise an actual video inference job and inspect timestamps/contact sheet.
- Add safe retry behavior and test restart recovery before treating background jobs as production-ready.
- Damage assessment, uncertainty intelligence, agent orchestration, Chennai map, NavIC receiver integration, exports, response planning, admin alert workflow, frontend component tests and deployment checks are not implemented.
- Location remains unavailable unless a verified source is supplied. No coordinates were generated.

## Requirements to preserve

Keep DisasterLens flood-focused and Chennai-pilot scoped. Use NavIC positioning only, with no GPS fallback; GPRS is not positioning. Clearly label simulated or manually entered data until a genuine NavIC receiver/source is available. Keep object detections separate from damage conclusions, show uncertainty, and require authorized human approval before any emergency alert is published.
