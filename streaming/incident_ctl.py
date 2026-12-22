"""
Shared read/write helper for operational incidents.

Incidents live in Postgres (the `incidents` table), not in a single
process's memory — so a manually triggered incident (from app_live.py's
sidebar) actually changes the orders streaming/producer.py generates next,
and active incidents survive a producer restart. producer.py both
auto-generates incidents and applies their effects; app_live.py only
triggers them on demand for a demo.
"""
import random
from datetime import datetime, timedelta

from sqlalchemy import text

KINDS = ["courier_delay", "kitchen_overload", "cancellation_spike"]
KIND_LABEL = {"courier_delay": "Courier delay", "kitchen_overload": "Kitchen overload",
             "cancellation_spike": "Cancellation spike"}
DESCRIPTIONS = {
    "courier_delay": "Courier delays at {name} — riders running well behind.",
    "kitchen_overload": "Kitchen overload at {name} — prep times spiking.",
    "cancellation_spike": "Order cancellations spiking at {name}.",
}


def trigger(engine, restaurant_id, restaurant_name, kind=None, minutes=(3, 8)):
    """Insert a new incident and return it as a dict."""
    kind = kind or random.choice(KINDS)
    now = datetime.now()
    ends = now + timedelta(minutes=random.uniform(*minutes))
    desc = DESCRIPTIONS[kind].format(name=restaurant_name)
    with engine.begin() as cx:
        cx.execute(text("""INSERT INTO incidents (kind, restaurant_id, started_at, ends_at, description)
                           VALUES (:kind, :rid, :s, :e, :d)"""),
                  dict(kind=kind, rid=restaurant_id, s=now, e=ends, d=desc))
    return dict(kind=kind, restaurant_id=restaurant_id, started_at=now, ends_at=ends, description=desc)


def active(engine, now=None):
    """Currently active incidents as [{kind, restaurant_id, ends_at}, ...]."""
    now = now or datetime.now()
    with engine.begin() as cx:
        rows = cx.execute(text("SELECT kind, restaurant_id, ends_at FROM incidents WHERE ends_at >= :now"),
                          {"now": now}).fetchall()
    return [dict(kind=r[0], restaurant_id=r[1], ends_at=r[2]) for r in rows]
