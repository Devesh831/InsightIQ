from __future__ import annotations

from datetime import timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.ai.assistant import demo_sql, execute_read_only, explain_results, generate_sql
from app.ai.sql_guard import SQLValidationError, validate_read_only_sql
from app.models import QueryLog


def _record_log(engine: Engine, question: str, sql: str | None, mode: str, status: str, row_count: int = 0, error: str | None = None) -> None:
    QueryLog.__table__.create(engine, checkfirst=True)
    with Session(engine) as session, session.begin():
        session.add(QueryLog(question=question[:1_000], generated_sql=sql, mode=mode,
                             status=status, row_count=row_count, error_message=error[:1_000] if error else None))


def _chart_hint(columns: list[str], rows: list[dict[str, Any]]) -> dict[str, str] | None:
    if not rows or len(columns) < 2:
        return None
    if "year" in columns and "month" in columns:
        for row in rows:
            row["_month"] = f"{int(row['year']):04d}-{int(row['month']):02d}"
        x = "_month"
    else:
        x = next((key for key in columns if isinstance(rows[0].get(key), str)), "")
    y = next((key for key in columns if key != x and key not in ("year", "month") and isinstance(rows[0].get(key), (int, float))), None)
    if y is None or not x:
        return None
    return {"type": "line" if "month" in x.lower() or "date" in x.lower() else "bar", "x": x, "y": y}


async def answer_question(engine: Engine, question: str, demo_mode: bool = False) -> dict[str, Any]:
    if demo_mode:
        return answer_demo_question(engine, question)
    mode = "openai"
    generated_sql: str | None = None
    try:
        generated_sql = await generate_sql(question)
    except Exception as exc:
        _record_log(engine, question, None, mode, "unavailable", error=str(exc))
        raise

    try:
        validated = validate_read_only_sql(generated_sql)
    except SQLValidationError as exc:
        _record_log(engine, question, generated_sql, mode, "rejected", error=str(exc))
        return {
            "question": question, "sql": generated_sql, "mode": mode,
            "validation": {"valid": False, "message": str(exc)},
            "execution": {"status": "not_run", "row_count": 0, "truncated": False},
            "columns": [], "rows": [], "chart": None, "explanation": str(exc),
            "explanation_source": "validation",
        }

    try:
        columns, rows, truncated = execute_read_only(engine, validated)
    except Exception as exc:
        error = str(exc)[:1_000]
        _record_log(engine, question, validated.sql, mode, "failed", error=error)
        return {
            "question": question, "sql": validated.sql, "mode": mode,
            "validation": {"valid": True, "message": "Read-only SQL passed validation."},
            "execution": {"status": "failed", "message": error, "row_count": 0, "truncated": False},
            "columns": [], "rows": [], "chart": None,
            "explanation": "The validated query could not be executed. Review the SQL and database schema.",
            "explanation_source": "system",
        }

    explanation, explanation_source = await explain_results(question, validated.sql, rows)
    _record_log(engine, question, validated.sql, mode, "success", len(rows))
    return {
        "question": question, "sql": validated.sql, "mode": mode,
        "validation": {"valid": True, "message": "Read-only SQL passed validation."},
        "execution": {"status": "success", "row_count": len(rows), "truncated": truncated,
                      "message": f"Returned at most {validated.row_limit} rows." if truncated else "Query completed."},
        "columns": columns, "rows": rows, "chart": _chart_hint(columns, rows),
        "explanation": explanation, "explanation_source": explanation_source,
    }


def answer_demo_question(engine: Engine, question: str) -> dict[str, Any]:
    """Run one of the explicit SQL templates without calling an LLM."""
    mode = "demo_template"
    generated_sql = demo_sql(question)
    try:
        validated = validate_read_only_sql(generated_sql)
    except SQLValidationError as exc:
        _record_log(engine, question, generated_sql, mode, "rejected", error=str(exc))
        return {"question": question, "sql": generated_sql, "mode": mode,
                "validation": {"valid": False, "message": str(exc)},
                "execution": {"status": "not_run", "row_count": 0, "truncated": False},
                "columns": [], "rows": [], "chart": None, "explanation": str(exc),
                "explanation_source": "validation"}
    try:
        columns, rows, truncated = execute_read_only(engine, validated)
    except Exception as exc:
        error = str(exc)[:1_000]
        _record_log(engine, question, validated.sql, mode, "failed", error=error)
        return {"question": question, "sql": validated.sql, "mode": mode,
                "validation": {"valid": True, "message": "Read-only SQL passed validation."},
                "execution": {"status": "failed", "message": error, "row_count": 0, "truncated": False},
                "columns": [], "rows": [], "chart": None,
                "explanation": "The validated query could not be executed. Review the SQL and database schema.",
                "explanation_source": "system"}
    _record_log(engine, question, validated.sql, mode, "success", len(rows))
    return {"question": question, "sql": validated.sql, "mode": mode,
            "validation": {"valid": True, "message": "Read-only SQL passed validation."},
            "execution": {"status": "success", "row_count": len(rows), "truncated": truncated,
                          "message": f"Returned at most {validated.row_limit} rows." if truncated else "Query completed."},
            "columns": columns, "rows": rows, "chart": _chart_hint(columns, rows),
            "explanation": f"Demo mode used a predefined SQL template. The database returned {len(rows)} row(s).",
            "explanation_source": "computed_summary"}


def query_history(engine: Engine, limit: int = 20) -> list[dict[str, Any]]:
    QueryLog.__table__.create(engine, checkfirst=True)
    with Session(engine) as session:
        logs = session.scalars(select(QueryLog).order_by(QueryLog.created_at.desc(), QueryLog.id.desc()).limit(limit)).all()
        return [{"id": row.id, "question": row.question, "sql": row.generated_sql,
                 "mode": row.mode, "status": row.status, "row_count": row.row_count,
                 "created_at": row.created_at.astimezone(timezone.utc).isoformat() if row.created_at.tzinfo else row.created_at.isoformat() + "Z"}
                for row in logs]
