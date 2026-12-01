# Implementation tasks

## Phase 1 — Foundation and dashboard

- [x] Establish architecture, project guidance and status documentation.
- [x] Create the React dashboard, FastAPI API, SQLAlchemy models and SQLite configuration.
- [x] Verify dashboard behavior and API checks.

## Phase 2 — Uploads and job records

- [x] Add JPG/JPEG/PNG/MP4 drag-and-drop upload, preview and browser validation.
- [x] Validate file extension, signature, size and private storage path on the server.
- [x] Store uploaded files outside the public frontend directory with unique IDs and database metadata.
- [x] Create a queued analysis job for each accepted upload.
- [x] Add the responsive dataset table, file details and loading, success, empty and error states.
- [x] Add upload API tests and verify the frontend production build.

## Milestone 3 — Image and video analysis (in progress)

- [x] Add full image decode checks, MP4 open/frame checks, duration limits and media metadata.
- [x] Add a single-worker CPU YOLO26n processing service, progress states and startup job recovery.
- [x] Store detections, video frame timestamps and private annotated outputs; expose analysis result APIs.
- [x] Display job progress, scope, detections and annotated outputs in the upload detail view.
- [x] Download official local YOLO26n weights and pass a direct CPU inference smoke test.
- [x] Add API tests for valid/invalid image and video data and result metadata.
- [ ] Verify full live upload-to-persisted-detection workflow and real video inference through the API.
- [ ] Verify job retry/recovery behavior and production suitability.
- [ ] Complete Milestone 3 only after end-to-end checks pass.

## Milestone 4 — Uncertainty and inspection priority

- [ ] Assess blur, visibility, confidence, isolated findings and evidence gaps.
- [ ] Explain evidence and uncertainty in review records.
- [ ] Add reviewer status updates and evidence-based inspection priority.

## Milestone 5 — Structured agents and response planning

- [ ] Add typed detection, damage, uncertainty, spatial, priority and response components.
- [ ] Orchestrate components with validation, execution state and logs; keep external LLM optional.
- [ ] Generate advisory recommendations from actual evidence only.

## Milestone 6 — Chennai map, NavIC and exports

- [ ] Add Leaflet/OpenStreetMap with a defined Chennai pilot area and clear sample-data labels.
- [ ] Add modular NavIC receiver/source input and explicit location provenance; do not fall back to GPS.
- [ ] Export GeoJSON, detection CSV and factual analysis summaries.

## Milestone 7 — Alerts, product integration and deployment

- [ ] Add role-based access and admin-only emergency alert approval/publication history.
- [ ] Add in-app notifications and evidence-linked alert drafts.
- [ ] Complete workflow, accessibility and responsive UI checks.
- [ ] Document and verify deployment configuration and limitations.
