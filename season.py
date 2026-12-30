"""Shared gameweek boundaries and date handling."""
from datetime import datetime, timedelta, timezone

START, END = 18, 38

def check(ok, why):
    if not ok:
        raise ValueError(why)

def timestamp(value):
    return datetime.fromisoformat(value.replace('Z','+00:00')).astimezone(timezone.utc)


# UTC review slots. Anchor the final day to the actual FPL deadline so a late
# runner doesn't shift the rest of the schedule or erase the T-10 review.
def next_review(checked, deadline):
    checked = checked.astimezone(timezone.utc)
    base = checked.replace(hour=checked.hour // 3 * 3, minute=13, second=0, microsecond=0)
    if base <= checked:
        base += timedelta(hours=3)
    if deadline is None:
        return base
    for start, end, step in ((1440, 360, 60), (360, 60, 30), (60, 0, 10)):
        for minutes in range(start, end, -step):
            slot = deadline - timedelta(minutes=minutes)
            if slot > checked:
                return min(base, slot) if minutes == 1440 else slot
    return deadline


def review_due(status):
    if not status.get('checked'):
        return None
    deadline = timestamp(status['deadline']) if status.get('deadline') else None
    return next_review(timestamp(status['checked']), deadline)


def review_grace(due, deadline):
    # Allow time for dispatch and for the report to be written.
    if deadline and deadline - due <= timedelta(hours=1):
        return timedelta(minutes=2)
    if deadline and deadline - due <= timedelta(hours=6):
        return timedelta(minutes=5)
    return timedelta(minutes=10)


def review_status(status, now):
    """The public site's copy can lag behind the private manager."""
    slot = review_due(status)
    deadline = timestamp(status['deadline']) if status.get('deadline') else None
    if not deadline:
        return 'Season complete', None
    if now >= deadline:
        return 'Awaiting new report', None
    if slot and now >= slot + review_grace(slot, deadline):
        if status.get('snapshot'):
            return 'Report out of date', None
        return 'Check overdue', slot
    if 'Waiting' in status.get('message', ''):
        return 'Verification pending', slot
    label = 'Lineup sealed' if status.get('saved') else 'Preparing lineup'
    return label, slot if slot != deadline else None
