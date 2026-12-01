from concurrent.futures import ThreadPoolExecutor
import json
import logging
from pathlib import Path
from threading import Lock

import cv2
from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings, get_settings
from app.database import SessionLocal, engine
from app.models import AnalysisJob, Dataset, Detection, utcnow

logger = logging.getLogger(__name__)
MODEL_NAME = "YOLO26n"
MODEL_SCOPE = "COCO-pretrained common-object detection only; not flood-water or building-damage classification."
ANNOTATED_MAX_EDGE = 320
MAX_CONTACT_SHEET_FRAMES = 12

_model = None
_model_path: str | None = None
_model_lock = Lock()
_worker_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="disasterlens-inference")


def get_analysis_scheduler():
    return enqueue_analysis_job


def enqueue_analysis_job(job_id: int) -> None:
    """Queue one job on a single CPU worker to limit memory use on this machine."""
    _worker_pool.submit(run_analysis_job, job_id)


def recover_analysis_jobs(target_engine=engine) -> None:
    """Mark interrupted work clearly and resume jobs that were still queued."""
    factory = sessionmaker(bind=target_engine, autoflush=False, autocommit=False)
    session = factory()
    try:
        interrupted = session.scalars(select(AnalysisJob).where(AnalysisJob.status == "processing")).all()
        for job in interrupted:
            job.status = "failed"
            job.error_message = "The backend restarted before this analysis finished. Retry the job to continue."
            job.completed_at = utcnow()
        queued_ids = session.scalars(
            select(AnalysisJob.id).where(AnalysisJob.status == "queued").order_by(AnalysisJob.id)
        ).all()
        session.commit()
    finally:
        session.close()
    for job_id in queued_ids:
        enqueue_analysis_job(job_id)


def _load_model(settings: Settings):
    global _model, _model_path
    model_path = Path(settings.yolo_model_path).expanduser().resolve()
    if not model_path.is_file():
        raise FileNotFoundError(f"YOLO model weights were not found at {model_path}.")
    with _model_lock:
        if _model is None or _model_path != str(model_path):
            import torch
            from ultralytics import YOLO

            torch.set_num_threads(2)
            _model = YOLO(str(model_path), task="detect")
            _model_path = str(model_path)
    return _model


def _job_session() -> Session:
    return SessionLocal()


def _set_progress(session: Session, job_id: int, progress: int) -> AnalysisJob | None:
    job = session.get(AnalysisJob, job_id)
    if job is None:
        return None
    job.progress = min(95, max(job.progress, progress))
    session.commit()
    return job


def _collect_frame_detections(result, job_id: int, frame_time: float | None) -> list[Detection]:
    boxes = result.boxes
    if boxes is None or len(boxes) == 0:
        return []
    rows: list[Detection] = []
    coordinates = boxes.xyxy.cpu().tolist()
    confidences = boxes.conf.cpu().tolist()
    class_ids = boxes.cls.cpu().tolist()
    for coordinates_xyxy, confidence, class_id in zip(coordinates, confidences, class_ids):
        class_name = result.names.get(int(class_id), f"class-{int(class_id)}")
        rows.append(
            Detection(
                job_id=job_id,
                class_name=str(class_name),
                confidence=float(confidence),
                bbox_json=json.dumps([round(float(value), 2) for value in coordinates_xyxy]),
                frame_time_seconds=frame_time,
            )
        )
    return rows


def _thumbnail(annotated_frame, timestamp: float) -> object:
    height, width = annotated_frame.shape[:2]
    scale = ANNOTATED_MAX_EDGE / max(height, width)
    preview = cv2.resize(annotated_frame, (max(1, round(width * scale)), max(1, round(height * scale))))
    cv2.putText(preview, f"{timestamp:.1f}s", (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(preview, f"{timestamp:.1f}s", (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (28, 45, 60), 1, cv2.LINE_AA)
    return preview


def _save_image_result(result, dataset: Dataset, job: AnalysisJob) -> list[Detection]:
    annotated = result.plot()
    output = Path(dataset.storage_path).with_name(f"{dataset.file_id}-annotated.jpg")
    if not cv2.imwrite(str(output), annotated):
        raise OSError("The annotated image could not be saved.")
    job.annotated_path = str(output)
    return _collect_frame_detections(result, job.id, None)


def _video_results(model, dataset: Dataset, job: AnalysisJob, settings: Settings, session: Session) -> list[Detection]:
    path = Path(dataset.storage_path)
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    detections: list[Detection] = []
    contact_frames = []
    try:
        if not capture.isOpened():
            raise ValueError("The MP4 could not be opened for analysis.")
        fps = float(capture.get(cv2.CAP_PROP_FPS))
        frame_count = int(capture.get(cv2.CAP_PROP_FRAME_COUNT))
        if fps <= 0 or frame_count <= 0:
            raise ValueError("The MP4 has no usable frame-rate or frame-count metadata.")
        frame_stride = max(1, round(fps * settings.video_sample_interval_seconds))
        sample_indexes = list(range(0, frame_count, frame_stride))[: settings.max_video_frames]
        if not sample_indexes:
            raise ValueError("The MP4 contains no frames to sample.")
        for sample_number, frame_index in enumerate(sample_indexes):
            capture.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
            ok, frame = capture.read()
            if not ok or frame is None or frame.size == 0:
                raise ValueError(f"The MP4 frame at {frame_index} could not be decoded.")
            timestamp = min(frame_index / fps, dataset.media_duration_seconds or frame_index / fps)
            result = model.predict(
                source=frame,
                conf=settings.detection_confidence,
                imgsz=settings.model_image_size,
                device="cpu",
                max_det=50,
                verbose=False,
                save=False,
            )[0]
            frame_detections = _collect_frame_detections(result, job.id, round(timestamp, 3))
            detections.extend(frame_detections)
            if len(contact_frames) < MAX_CONTACT_SHEET_FRAMES:
                contact_frames.append(_thumbnail(result.plot(), timestamp))
            if sample_number % 5 == 4 or sample_number == len(sample_indexes) - 1:
                _set_progress(session, job.id, 5 + round(85 * (sample_number + 1) / len(sample_indexes)))
        rows = []
        for offset in range(0, len(contact_frames), 4):
            batch = contact_frames[offset:offset + 4]
            if len(batch) < 4:
                blank = batch[-1].copy()
                blank[:] = (245, 247, 249)
                while len(batch) < 4:
                    batch.append(blank.copy())
            rows.append(cv2.hconcat(batch))
        contact_sheet = cv2.vconcat(rows)
        output = path.with_name(f"{dataset.file_id}-annotated.jpg")
        if not cv2.imwrite(str(output), contact_sheet):
            raise OSError("The annotated video frame sheet could not be saved.")
        job.annotated_path = str(output)
        return detections
    finally:
        capture.release()


def _friendly_error(error: Exception, settings: Settings) -> str:
    if isinstance(error, FileNotFoundError):
        return f"Configured model weights were not found. Set YOLO_MODEL_PATH to the YOLO26n weight file."
    if isinstance(error, MemoryError):
        return "Inference ran out of available memory. Try a smaller image or video."
    if "out of memory" in str(error).lower():
        return "Inference ran out of available memory. Try a smaller image or video."
    return "Object detection could not be completed. Check the backend logs and retry the job."


def run_analysis_job(job_id: int) -> None:
    """Run CPU inference asynchronously and persist only genuine model results."""
    settings = get_settings()
    session = _job_session()
    annotated_path: Path | None = None
    try:
        job = session.get(AnalysisJob, job_id)
        if job is None or job.status != "queued":
            return
        dataset = session.get(Dataset, job.dataset_id)
        if dataset is None:
            raise FileNotFoundError("The dataset record no longer exists.")
        job.status = "processing"
        job.progress = 2
        job.error_message = None
        job.model_name = f"{MODEL_NAME} (COCO pretrained)"
        job.model_scope = MODEL_SCOPE
        job.annotated_path = None
        session.execute(delete(Detection).where(Detection.job_id == job_id))
        session.commit()

        model = _load_model(settings)
        if dataset.media_type == "video/mp4":
            detections = _video_results(model, dataset, job, settings, session)
        else:
            result = model.predict(
                source=dataset.storage_path,
                conf=settings.detection_confidence,
                imgsz=settings.model_image_size,
                device="cpu",
                max_det=50,
                verbose=False,
                save=False,
            )[0]
            detections = _save_image_result(result, dataset, job)

        annotated_path = Path(job.annotated_path) if job.annotated_path else None
        session.add_all(detections)
        job.status = "completed"
        job.progress = 100
        job.error_message = None
        job.completed_at = utcnow()
        session.commit()
    except Exception as error:
        session.rollback()
        logger.exception("Analysis job %s failed", job_id)
        if annotated_path is not None:
            annotated_path.unlink(missing_ok=True)
        failed_job = session.get(AnalysisJob, job_id)
        if failed_job is not None:
            failed_job.status = "failed"
            failed_job.progress = min(failed_job.progress, 95)
            failed_job.error_message = _friendly_error(error, settings)
            failed_job.completed_at = utcnow()
            session.commit()
    finally:
        session.close()
