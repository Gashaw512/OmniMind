from __future__ import annotations

import logging
import signal
import threading
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import Engine, create_engine, delete, select, text
from sqlalchemy.orm import Session, sessionmaker

from packages.core.config import get_settings
from packages.core.database import bind_worker_organization
from packages.identity.models import Document, DocumentChunk, DocumentVersion, IngestionJob
from packages.knowledge.ingestion import extract_text, split_chunks
from packages.knowledge.storage import LocalObjectStore

logger = logging.getLogger("omnimind.worker")
settings = get_settings()
object_store = LocalObjectStore()


@dataclass(frozen=True)
class ClaimedJob:
    id: uuid.UUID
    organization_id: uuid.UUID
    document_id: uuid.UUID
    document_version_id: uuid.UUID
    generation: int
    attempt_count: int
    max_attempts: int


def retry_delay_seconds(attempt_count: int) -> int:
    """Bound exponential retry delays so a broken file cannot block the queue."""
    if attempt_count <= 1:
        return 2
    if attempt_count >= 9:
        return 300
    delays = (0, 2, 4, 8, 16, 32, 64, 128, 256, 300)
    return delays[attempt_count]


def claim_job(engine: Engine, worker_id: str, lease_seconds: int) -> ClaimedJob | None:
    with engine.begin() as connection:
        row = (
            connection.execute(
                text(
                    "SELECT job_id, organization_id, document_id, document_version_id, "
                    "generation, attempt_count, max_attempts "
                    "FROM public.omnimind_claim_ingestion_job(:worker_id, :lease_seconds)"
                ),
                {"worker_id": worker_id, "lease_seconds": lease_seconds},
            )
            .mappings()
            .first()
        )
    if row is None:
        return None
    return ClaimedJob(
        id=row["job_id"],
        organization_id=row["organization_id"],
        document_id=row["document_id"],
        document_version_id=row["document_version_id"],
        generation=row["generation"],
        attempt_count=row["attempt_count"],
        max_attempts=row["max_attempts"],
    )


def _complete_job(
    session: Session, claimed: ClaimedJob, worker_id: str, content_chunks: list[str]
) -> None:
    job = session.scalar(
        select(IngestionJob).where(
            IngestionJob.id == claimed.id,
            IngestionJob.state == "processing",
            IngestionJob.locked_by == worker_id,
        )
    )
    version = session.scalar(
        select(DocumentVersion)
        .where(DocumentVersion.id == claimed.document_version_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    document = session.scalar(
        select(Document)
        .where(Document.id == claimed.document_id)
        .with_for_update()
        .execution_options(populate_existing=True)
    )
    if job is None or version is None or document is None:
        return
    if version.processing_generation != claimed.generation:
        job.state = "completed"
        job.finished_at = datetime.now(UTC)
        job.locked_at = None
        job.locked_by = None
        job.last_error = "Superseded processing generation"
        return

    session.execute(delete(DocumentChunk).where(DocumentChunk.document_version_id == version.id))
    session.add_all(
        DocumentChunk(
            organization_id=claimed.organization_id,
            document_id=claimed.document_id,
            document_version_id=version.id,
            chunk_index=index,
            content=chunk,
            metadata_json={"filename": version.filename, "version": version.version_number},
        )
        for index, chunk in enumerate(content_chunks)
    )
    version.status = "completed" if content_chunks else "failed"
    version.error_message = None if content_chunks else "No extractable text was found"
    latest_version_number = session.scalar(
        select(DocumentVersion.version_number)
        .where(DocumentVersion.document_id == document.id)
        .order_by(DocumentVersion.version_number.desc())
        .limit(1)
    )
    current_version = (
        session.scalar(
            select(DocumentVersion)
            .where(DocumentVersion.id == document.current_version_id)
            .execution_options(populate_existing=True)
        )
        if document.current_version_id is not None
        else None
    )
    if content_chunks and (
        current_version is None or version.version_number > current_version.version_number
    ):
        document.current_version_id = version.id
    if latest_version_number == version.version_number:
        document.status = version.status
        document.error_message = version.error_message
    job.state = "completed" if content_chunks else "failed"
    job.finished_at = datetime.now(UTC)
    job.locked_at = None
    job.locked_by = None
    job.last_error = version.error_message


def _fail_or_retry_job(
    session_factory: sessionmaker[Session], claimed: ClaimedJob, worker_id: str, error: Exception
) -> None:
    session = session_factory()
    try:
        bind_worker_organization(session, claimed.organization_id, claimed.id, worker_id)
        job = session.scalar(
            select(IngestionJob).where(
                IngestionJob.id == claimed.id,
                IngestionJob.state == "processing",
                IngestionJob.locked_by == worker_id,
            )
        )
        if job is None:
            return
        retry = job.attempt_count < job.max_attempts
        safe_error = f"{type(error).__name__}: document processing failed"[:1000]
        version = session.scalar(
            select(DocumentVersion)
            .where(DocumentVersion.id == claimed.document_version_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        document = session.scalar(
            select(Document)
            .where(Document.id == claimed.document_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if version is not None and version.processing_generation == claimed.generation:
            version.status = "queued" if retry else "failed"
            version.error_message = safe_error
            if document is not None:
                latest = session.scalar(
                    select(DocumentVersion.version_number)
                    .where(DocumentVersion.document_id == document.id)
                    .order_by(DocumentVersion.version_number.desc())
                    .limit(1)
                )
                if latest == version.version_number:
                    document.status = version.status
                    document.error_message = safe_error
        job.last_error = safe_error
        job.locked_at = None
        job.locked_by = None
        if retry:
            job.state = "queued"
            job.available_at = datetime.now(UTC) + timedelta(
                seconds=retry_delay_seconds(job.attempt_count)
            )
        else:
            job.state = "failed"
            job.finished_at = datetime.now(UTC)
        session.commit()
    except Exception:
        session.rollback()
        logger.error(
            "ingestion_retry_state_update_failed",
            extra={"job_id": str(claimed.id), "organization_id": str(claimed.organization_id)},
        )
    finally:
        session.close()


def process_job(
    session_factory: sessionmaker[Session], claimed: ClaimedJob, worker_id: str
) -> None:
    session = session_factory()
    try:
        bind_worker_organization(session, claimed.organization_id, claimed.id, worker_id)
        job = session.scalar(
            select(IngestionJob).where(
                IngestionJob.id == claimed.id,
                IngestionJob.state == "processing",
                IngestionJob.locked_by == worker_id,
            )
        )
        if job is None:
            return
        version = session.scalar(
            select(DocumentVersion).where(DocumentVersion.id == claimed.document_version_id)
        )
        document = session.scalar(select(Document).where(Document.id == claimed.document_id))
        if version is None or document is None:
            return
        if version.processing_generation != claimed.generation:
            _complete_job(session, claimed, worker_id, [])
            session.commit()
            return
        version.status = "processing"
        version.error_message = None
        latest = session.scalar(
            select(DocumentVersion.version_number)
            .where(DocumentVersion.document_id == document.id)
            .order_by(DocumentVersion.version_number.desc())
            .limit(1)
        )
        if latest == version.version_number:
            document.status = "processing"
            document.error_message = None
        session.commit()

        raw = object_store.get(version.object_key)
        content_chunks = split_chunks(extract_text(version.filename, raw))
        _complete_job(session, claimed, worker_id, content_chunks)
        session.commit()
        logger.info(
            "ingestion_job_completed",
            extra={"job_id": str(claimed.id), "organization_id": str(claimed.organization_id)},
        )
    except Exception as error:
        session.rollback()
        _fail_or_retry_job(session_factory, claimed, worker_id, error)
        logger.warning(
            "ingestion_job_failed",
            extra={
                "job_id": str(claimed.id),
                "organization_id": str(claimed.organization_id),
                "attempt": claimed.attempt_count,
                "exception_type": type(error).__name__,
            },
        )
    finally:
        session.close()


def run_worker(stop: threading.Event | None = None) -> None:
    if not settings.worker_database_url:
        raise RuntimeError("OMNIMIND_WORKER_DATABASE_URL is required for the ingestion worker")
    stop_event = stop or threading.Event()
    worker_id = f"{uuid.uuid4()}"
    engine = create_engine(
        settings.worker_database_url,
        pool_pre_ping=True,
        pool_size=2,
        max_overflow=0,
        pool_recycle=1800,
    )
    session_factory = sessionmaker(bind=engine, expire_on_commit=False)
    logger.info("ingestion_worker_started", extra={"worker_id": worker_id})
    try:
        while not stop_event.is_set():
            try:
                claimed = claim_job(engine, worker_id, settings.ingestion_lease_seconds)
                if claimed is not None:
                    process_job(session_factory, claimed, worker_id)
                    continue
            except Exception as error:
                logger.error(
                    "ingestion_worker_poll_failed",
                    extra={"worker_id": worker_id, "exception_type": type(error).__name__},
                )
            stop_event.wait(settings.ingestion_poll_interval_seconds)
    finally:
        engine.dispose()
        logger.info("ingestion_worker_stopped", extra={"worker_id": worker_id})


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    stop_event = threading.Event()
    signal.signal(signal.SIGTERM, lambda _signum, _frame: stop_event.set())
    signal.signal(signal.SIGINT, lambda _signum, _frame: stop_event.set())
    run_worker(stop_event)


if __name__ == "__main__":
    main()
