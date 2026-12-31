from dataclasses import dataclass, field


@dataclass
class QualityReport:
    source: str
    rows_read: int = 0
    rows_accepted: int = 0
    rows_rejected: int = 0
    reasons: dict[str, int] = field(default_factory=dict)
    _rejected_rows: set[object] = field(default_factory=set, repr=False)

    @property
    def status(self) -> str:
        if self.rows_rejected == 0:
            return "passed"
        return "warning" if self.rows_accepted else "failed"

    def reject(self, reason: str, row_id: object | None = None) -> None:
        if row_id is None or row_id not in self._rejected_rows:
            self.rows_rejected += 1
        if row_id is not None:
            self._rejected_rows.add(row_id)
        self.reasons[reason] = self.reasons.get(reason, 0) + 1


def summarize_reports(reports: list[QualityReport]) -> dict[str, object]:
    return {
        "tables": [
            {
                "source": report.source,
                "rows_read": report.rows_read,
                "rows_accepted": report.rows_accepted,
                "rows_rejected": report.rows_rejected,
                "status": report.status,
                "reasons": report.reasons,
            }
            for report in reports
        ],
        "overall_status": "failed" if any(item.status == "failed" for item in reports)
        else "warning" if any(item.status == "warning" for item in reports) else "passed",
    }
