from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import Base, ensure_analysis_columns, ensure_dataset_file_ids, engine
from app import models  # noqa: F401 ? registers SQLAlchemy models with Base metadata
from app.routers import router
from app.services.analysis import recover_analysis_jobs


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_dataset_file_ids(engine)
    ensure_analysis_columns(engine)
    recover_analysis_jobs(engine)
    yield


settings = get_settings()
app = FastAPI(title="DisasterLens AI API", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins,
                   allow_credentials=False, allow_methods=["GET", "POST", "PATCH"],
                   allow_headers=["Content-Type", "Authorization"])
app.include_router(router)


@app.get("/api/health")
def health():
    return {"status": "ok", "service": "disasterlens-api"}
