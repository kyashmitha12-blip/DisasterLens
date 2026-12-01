from uuid import uuid4

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def _engine_options(url: str) -> dict:
    if url.startswith("sqlite"):
        return {"connect_args": {"check_same_thread": False}}
    return {"pool_pre_ping": True}


engine = create_engine(get_settings().database_url, **_engine_options(get_settings().database_url))
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def ensure_dataset_file_ids(target_engine=engine) -> None:
    """Add stable upload identifiers to databases created before Phase 2."""
    inspector = inspect(target_engine)
    if "datasets" not in inspector.get_table_names():
        return

    columns = {column["name"] for column in inspector.get_columns("datasets")}
    with target_engine.begin() as connection:
        if "file_id" not in columns:
            connection.execute(text("ALTER TABLE datasets ADD COLUMN file_id VARCHAR(36)"))
        missing_ids = connection.execute(
            text("SELECT id FROM datasets WHERE file_id IS NULL")
        ).scalars().all()
        for dataset_id in missing_ids:
            connection.execute(
                text("UPDATE datasets SET file_id = :file_id WHERE id = :dataset_id"),
                {"file_id": str(uuid4()), "dataset_id": dataset_id},
            )
        connection.execute(
            text("CREATE UNIQUE INDEX IF NOT EXISTS ix_datasets_file_id ON datasets (file_id)")
        )


def ensure_analysis_columns(target_engine=engine) -> None:
    """Apply additive metadata columns to the local database created in earlier phases."""
    additions = {
        "datasets": {
            "media_width": "INTEGER",
            "media_height": "INTEGER",
            "media_duration_seconds": "FLOAT",
            "video_codec": "VARCHAR(16)",
        },
        "analysis_jobs": {
            "model_name": "VARCHAR(120)",
            "model_scope": "VARCHAR(255)",
            "annotated_path": "VARCHAR(1024)",
        },
        "detections": {"frame_time_seconds": "FLOAT"},
    }
    inspector = inspect(target_engine)
    tables = set(inspector.get_table_names())
    with target_engine.begin() as connection:
        for table, columns_to_add in additions.items():
            if table not in tables:
                continue
            existing = {column["name"] for column in inspector.get_columns(table)}
            for name, sql_type in columns_to_add.items():
                if name not in existing:
                    connection.execute(text(f"ALTER TABLE {table} ADD COLUMN {name} {sql_type}"))


def get_db():
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
