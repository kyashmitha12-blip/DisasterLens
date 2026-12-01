from datetime import datetime

from pydantic import BaseModel, ConfigDict


class Metric(BaseModel):
    value: int


class ActivityItem(BaseModel):
    id: int
    dataset_name: str
    status: str
    created_at: datetime


class IncidentSummary(BaseModel):
    id: int
    name: str
    summary: str
    status: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DashboardResponse(BaseModel):
    datasets: Metric
    detections: Metric
    verification_locations: Metric
    high_priority: Metric
    pending_alerts: Metric
    active_incident: IncidentSummary | None
    recent_activity: list[ActivityItem]


class AnalysisJobSummary(BaseModel):
    id: int
    status: str
    progress: int
    started_at: datetime
    error_message: str | None = None


class UploadRecord(BaseModel):
    id: int
    file_id: str
    filename: str
    media_type: str
    size_bytes: int
    status: str
    uploaded_at: datetime
    analysis_job: AnalysisJobSummary | None


class UploadListResponse(BaseModel):
    items: list[UploadRecord]
    total: int
    max_size_bytes: int
    allowed_extensions: list[str]


class DetectionRecord(BaseModel):
    id: int
    class_name: str
    confidence: float
    bbox: list[float]
    frame_time_seconds: float | None


class UploadAnalysisResponse(BaseModel):
    file_id: str
    job_id: int
    job_status: str
    progress: int
    error_message: str | None
    model_name: str | None
    model_scope: str | None
    media_width: int | None
    media_height: int | None
    media_duration_seconds: float | None
    video_codec: str | None
    annotated_url: str | None
    detections: list[DetectionRecord]
