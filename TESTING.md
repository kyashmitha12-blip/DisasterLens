# Testing and deployment notes

Updated: 2026-12-01

## Milestone 3 checks run

From `backend/`:

- `.\.venv\Scripts\python.exe -m pytest -q`: **16 passed** in 3.59 seconds. One upstream Starlette deprecation warning remains for its httpx-based test client.
- `.\.venv\Scripts\python.exe -m pip check`: **No broken requirements found.**
- Tests cover supported JPG/JPEG/PNG/MP4 with decodable files, empty and unsupported uploads, invalid signatures, corrupt and mismatched images, invalid MP4 data, server size limits, private storage path protection, unique IDs, queued jobs and analysis metadata.
- The API test fixture replaces the background scheduler with a no-op. These tests verify upload/API behavior; they do not verify real inference through the worker.

From `frontend/`:

- `npm run build`: **passed** in 5.67 seconds. TypeScript project build and Vite production bundle completed; output was written to `frontend/dist/`.

Real model smoke test from `backend/`:

- Command: `.venv\Scripts\python.exe -c "from ultralytics import YOLO; from pathlib import Path; import ultralytics; p=Path(ultralytics.__file__).parent/'assets'/'bus.jpg'; m=YOLO('models/yolo26n.pt'); r=m.predict(source=str(p),device='cpu',imgsz=640,verbose=False)[0]; print('smoke_image=',p.name,'detections=',[(r.names[int(c)],round(float(s),3)) for c,s in zip(r.boxes.cls,r.boxes.conf)])"`
- **Passed.** Official YOLO26n weights (`backend/models/yolo26n.pt`, 5,544,453 bytes) loaded on CPU and returned one bus and four person detections for the bundled Ultralytics `bus.jpg` sample. This is a model load/inference smoke check only, not a DisasterLens uploaded-file workflow check or flood/damage assessment.

## Not verified yet

- Starting the API as a live server after the Milestone 3 changes and running an upload through the real worker into persisted detections and an annotated output.
- Running a real uploaded MP4 through inference and verifying timestamps and its annotated contact sheet.
- Restart recovery, job retry, sustained memory use and deployment behavior.
- Frontend browser interaction after the new analysis result view was added.

The inference worker is configured for one CPU job at a time. Default video sampling is one frame every 2 seconds, up to 150 frames, and the default maximum duration is 300 seconds. These are configuration limits, not a deployment capacity claim.

## Previous phase checks

Phase 1 and Phase 2 had a frontend build and live API checks recorded before Milestone 3. Their original upload-only API checks have since been replaced by the stronger media-decoding tests above. The existing dashboard and upload workspace were preserved.

## Environment and dependencies

- Node.js v26.7.0 and npm 11.19.0.
- Python 3.12.10 through `backend/.venv`.
- `backend/requirements-phase2.txt` is the API and test dependency set. `backend/requirements-phase3.txt` adds Pillow and the pinned headless Ultralytics runtime; `requirements.txt` includes the Milestone 3 set.
- Official YOLO26n weights are stored locally in `backend/models/yolo26n.pt` and excluded by `.gitignore` (`models/*.pt`). A fresh checkout needs the weight file separately or a configured `YOLO_MODEL_PATH`; jobs report failure if weights are absent.
- Hardware check before installation: 15.6 GB total RAM, 3.5 GB available, 10.5 GB free disk and 18 logical CPU threads; no NVIDIA runtime was visible. The model was tested on CPU.

## Git and deployment

The original local project history is retained locally on `local-project-history`. Published `main` is based on the existing GitHub `main` history and contains the complete backend and frontend source. The local YOLO weights and TypeScript build metadata are excluded from the published tree; `.env` files, virtual environments, upload data, frontend dependencies and build output are also excluded.

Deployment is not configured or verified. Before deployment, set an explicit `DATABASE_URL`, configure allowed frontend origins, provide persistent private file storage, supply the model weights, and add authentication. Hosting memory, CPU time and persistent model/upload storage need testing on the selected platform.
