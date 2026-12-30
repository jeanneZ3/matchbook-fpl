"""Shared gameweek boundaries and date handling."""
from datetime import datetime, timezone

START, END = 18, 38

def check(ok, why):
    if not ok:
        raise ValueError(why)

def timestamp(value):
    return datetime.fromisoformat(value.replace('Z','+00:00')).astimezone(timezone.utc)
