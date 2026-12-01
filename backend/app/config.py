from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./disasterlens.db"
    api_cors_origins: str = "http://localhost:5173"
    upload_dir: str = "./var/uploads"
    max_upload_mb: int = Field(default=100, ge=1, le=2048)
    yolo_model_path: str = "./models/yolo26n.pt"
    max_video_duration_seconds: int = Field(default=300, ge=1, le=3600)
    video_sample_interval_seconds: int = Field(default=2, ge=1, le=30)
    max_video_frames: int = Field(default=150, ge=1, le=300)
    detection_confidence: float = Field(default=0.25, ge=0.01, le=0.99)
    model_image_size: int = Field(default=640, ge=320, le=1280)

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.api_cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
