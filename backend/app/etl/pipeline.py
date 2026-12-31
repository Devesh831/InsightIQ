from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.db.session import engine as default_engine
from app.etl.data_quality import QualityReport, summarize_reports
from app.etl.extraction import TABLE_MODELS, extract_csv_files
from app.etl.loading import load_frame, validate_foreign_keys
from app.etl.transformation import transform_frame
from app.models import Base, PipelineRun

logger = logging.getLogger("insightiq.etl")
LOAD_ORDER = ("customers", "products", "marketing_campaigns", "orders", "order_items", "payments", "inventory")


def run_pipeline(source_dir: str | Path, target_engine: Engine = default_engine) -> dict[str, object]:
    """Run CSV ETL and persist a pipeline monitoring record."""
    Base.metadata.create_all(target_engine)
    started = datetime.now(timezone.utc)
    reports: list[QualityReport] = []
    loaded_total = 0
    processed_total = 0
    status = "success"
    try:
        extracted = extract_csv_files(source_dir)
        if not extracted:
            raise ValueError("No recognized table CSV files were found")
        with Session(target_engine) as session, session.begin():
            for table_name in LOAD_ORDER:
                source = extracted.get(table_name)
                if source is None:
                    continue
                result = transform_frame(source, TABLE_MODELS[table_name], table_name)
                cleaned = validate_foreign_keys(session, TABLE_MODELS[table_name], result.frame, result.report)
                reports.append(result.report)
                processed_total += result.report.rows_read
                loaded_total += load_frame(session, TABLE_MODELS[table_name], cleaned)
        summary = summarize_reports(reports)
        if summary["overall_status"] != "passed":
            status = "completed_with_warnings"
    except Exception as exc:
        logger.exception("ETL pipeline failed")
        status = "failed"
        summary = summarize_reports(reports)
        summary["error"] = str(exc)[:1000]

    failed_total = sum(report.rows_rejected for report in reports)
    finished = datetime.now(timezone.utc)
    with Session(target_engine) as session, session.begin():
        run = PipelineRun(
            pipeline_name="csv_ingestion", status=status,
            records_processed=processed_total, records_loaded=loaded_total,
            records_failed=failed_total, quality_status=str(summary["overall_status"]),
            started_at=started, finished_at=finished,
            summary=json.dumps(summary, default=str),
        )
        session.add(run)
        session.flush()
        run_id = run.id
    result = {
        "run_id": run_id, "status": status, "records_processed": processed_total,
        "records_loaded": loaded_total, "records_failed": failed_total,
        "quality_status": summary["overall_status"], "started_at": started.isoformat(),
        "finished_at": finished.isoformat(), "details": summary,
    }
    logger.info("ETL run %s: %s", run_id, result)
    return result
