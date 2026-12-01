import json
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.database import get_db
from app.models import (AlertStatus, AnalysisJob, Dataset, Detection, EmergencyAlert,
                        Incident, InspectionTask)
from app.schemas import (ActivityItem, AnalysisJobSummary, DashboardResponse, IncidentSummary,
                         DetectionRecord, Metric, UploadAnalysisResponse, UploadListResponse, UploadRecord)
from app.services.analysis import get_analysis_scheduler
from app.services.uploads import ALLOWED_EXTENSIONS, store_upload

router = APIRouter(prefix="/api")


def _upload_record(dataset: Dataset, job: AnalysisJob | None) -> UploadRecord:
    job_summary = None
    if job is not None:
        job_summary = AnalysisJobSummary(id=job.id, status=job.status, progress=job.progress,
            started_at=job.started_at, error_message=job.error_message)
    return UploadRecord(
        id=dataset.id,
        file_id=dataset.file_id,
        filename=dataset.filename,
        media_type=dataset.media_type,
        size_bytes=dataset.size_bytes,
        status=dataset.status,
        uploaded_at=dataset.uploaded_at,
        analysis_job=job_summary,
    )


@router.get("/dashboard", response_model=DashboardResponse)
def dashboard(db: Session = Depends(get_db)) -> DashboardResponse:
    count = lambda model: db.scalar(select(func.count()).select_from(model)) or 0
    active_incident = db.scalar(
        select(Incident).where(Incident.status.in_(["active", "monitoring"])).order_by(Incident.created_at.desc())
    )
    jobs = db.scalars(select(AnalysisJob).order_by(AnalysisJob.started_at.desc()).limit(6)).all()
    activity = []
    for job in jobs:
        dataset = db.get(Dataset, job.dataset_id)
        if dataset:
            activity.append(ActivityItem(id=job.id, dataset_name=dataset.filename,
                                         status=job.status, created_at=job.started_at))
    pending_alerts = db.scalar(select(func.count()).select_from(EmergencyAlert).where(
        EmergencyAlert.status.in_([AlertStatus.draft.value, AlertStatus.pending_review.value]))) or 0
    verification = db.scalar(select(func.count()).select_from(InspectionTask).where(
        InspectionTask.status.in_(["pending", "in_review"]))) or 0
    high_priority = db.scalar(select(func.count()).select_from(InspectionTask).where(
        InspectionTask.priority == "high", InspectionTask.status.in_(["pending", "in_review"]))) or 0
    return DashboardResponse(
        datasets=Metric(value=count(Dataset)), detections=Metric(value=count(Detection)),
        verification_locations=Metric(value=verification), high_priority=Metric(value=high_priority),
        pending_alerts=Metric(value=pending_alerts),
        active_incident=IncidentSummary.model_validate(active_incident) if active_incident else None,
        recent_activity=activity,
    )


@router.get("/uploads", response_model=UploadListResponse)
def list_uploads(
    db: Session = Depends(get_db), settings: Settings = Depends(get_settings)
) -> UploadListResponse:
    rows = db.execute(
        select(Dataset, AnalysisJob)
        .outerjoin(AnalysisJob, AnalysisJob.dataset_id == Dataset.id)
        .order_by(Dataset.uploaded_at.desc(), Dataset.id.desc())
    ).all()
    return UploadListResponse(
        items=[_upload_record(dataset, job) for dataset, job in rows],
        total=len(rows),
        max_size_bytes=settings.max_upload_mb * 1024 * 1024,
        allowed_extensions=ALLOWED_EXTENSIONS,
    )


@router.get("/uploads/{file_id}", response_model=UploadRecord)
def get_upload(file_id: str, db: Session = Depends(get_db)) -> UploadRecord:
    row = db.execute(
        select(Dataset, AnalysisJob)
        .outerjoin(AnalysisJob, AnalysisJob.dataset_id == Dataset.id)
        .where(Dataset.file_id == file_id)
        .order_by(AnalysisJob.id.desc())
    ).first()
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Upload record not found.")
    return _upload_record(*row)


@router.get("/uploads/{file_id}/analysis", response_model=UploadAnalysisResponse)
def get_upload_analysis(file_id: str, db: Session = Depends(get_db)) -> UploadAnalysisResponse:
    dataset = db.scalar(select(Dataset).where(Dataset.file_id == file_id))
    if dataset is None:
        raise HTTPException(status_code=404, detail="Upload record not found.")
    job = db.scalar(select(AnalysisJob).where(AnalysisJob.dataset_id == dataset.id).order_by(AnalysisJob.id.desc()))
    if job is None:
        raise HTTPException(status_code=404, detail="Analysis job not found.")
    detections = [DetectionRecord(id=item.id, class_name=item.class_name, confidence=item.confidence,
        bbox=json.loads(item.bbox_json), frame_time_seconds=item.frame_time_seconds)
        for item in db.scalars(select(Detection).where(Detection.job_id == job.id).order_by(Detection.id))]
    annotated_url = f"/api/uploads/{file_id}/analysis/annotated" if job.annotated_path and Path(job.annotated_path).is_file() else None
    return UploadAnalysisResponse(file_id=file_id, job_id=job.id, job_status=job.status,
        progress=job.progress, error_message=job.error_message, model_name=job.model_name,
        model_scope=job.model_scope, media_width=dataset.media_width, media_height=dataset.media_height,
        media_duration_seconds=dataset.media_duration_seconds, video_codec=dataset.video_codec,
        annotated_url=annotated_url, detections=detections)


@router.get("/uploads/{file_id}/analysis/annotated")
def get_annotated_result(file_id: str, db: Session = Depends(get_db)):
    dataset = db.scalar(select(Dataset).where(Dataset.file_id == file_id))
    job = db.scalar(select(AnalysisJob).where(AnalysisJob.dataset_id == dataset.id).order_by(AnalysisJob.id.desc())) if dataset else None
    if job is None or not job.annotated_path:
        raise HTTPException(status_code=404, detail="Annotated analysis output is not available.")
    output = Path(job.annotated_path).resolve()
    upload_root = Path(dataset.storage_path).resolve().parent
    if output.parent != upload_root or not output.is_file():
        raise HTTPException(status_code=404, detail="Annotated analysis output is not available.")
    return FileResponse(output, media_type="image/jpeg", filename=f"{file_id}-annotated.jpg")


@router.post("/uploads", response_model=UploadRecord, status_code=status.HTTP_201_CREATED)
async def create_upload(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    schedule=Depends(get_analysis_scheduler),
) -> UploadRecord:
    stored = await store_upload(file, settings)
    dataset = Dataset(
        file_id=stored.file_id,
        filename=stored.filename,
        media_type=stored.media_type,
        storage_path=stored.storage_path,
        size_bytes=stored.size_bytes,
        media_width=stored.media_width,
        media_height=stored.media_height,
        media_duration_seconds=stored.media_duration_seconds,
        video_codec=stored.video_codec,
        status="uploaded",
        location_source="unavailable",
        latitude=None,
        longitude=None,
    )
    job = AnalysisJob(dataset=dataset, status="queued", progress=0)
    db.add(dataset)
    db.add(job)
    try:
        db.commit()
        db.refresh(dataset)
        db.refresh(job)
    except SQLAlchemyError as error:
        db.rollback()
        from pathlib import Path

        Path(stored.storage_path).unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="The upload could not be recorded. Please try again.",
        ) from error
    schedule(job.id)
    return _upload_record(dataset, job)
