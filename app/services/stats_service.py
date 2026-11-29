"""Repair statistics shared by the dashboard and the repairs API."""

from collections import defaultdict
from datetime import date, timedelta

from app.domain import repair_status
from app.extensions import db
from app.models import Repair
from app.schemas import RepairsTimelinePoint


def weekly_status_timeline(days: int = 365) -> list[RepairsTimelinePoint]:
    """Repairs per ISO calendar week (German "KW") and status, by intake date."""
    cutoff = date.today() - timedelta(days=days)
    rows = (
        db.session.query(Repair.datum, Repair.status)
        .filter(Repair.datum >= cutoff)
        .all()
    )
    # Grouped in Python: database-agnostic and correct at year boundaries
    counts: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for row in rows:
        iso_year, iso_week, _ = row.datum.isocalendar()
        counts[f"{iso_year}-{iso_week:02d}"][row.status] += 1

    points = []
    for week_key in sorted(counts):
        year, week = week_key.split("-")
        week_counts = counts[week_key]
        points.append(
            RepairsTimelinePoint(
                week=week_key,
                label=f"KW {int(week)} {year}",
                offen=week_counts.get(repair_status.OPEN, 0),
                in_bearbeitung=week_counts.get(repair_status.IN_PROGRESS, 0),
                abgeschlossen=week_counts.get(repair_status.REPAIRED, 0),
                nicht_repariert=week_counts.get(repair_status.NOT_REPAIRED, 0),
            )
        )
    return points
