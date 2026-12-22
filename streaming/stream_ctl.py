"""
Shared pause/resume switch for the live order streamer.

Backed by a single-row Postgres table (not a process-local flag) so
app_live.py's sidebar toggle and streaming/producer.py — separate
processes — agree on the state immediately, and it survives a producer
restart.
"""
from datetime import datetime

from sqlalchemy import text


def is_paused(engine):
    with engine.begin() as cx:
        row = cx.execute(text("SELECT paused FROM stream_control WHERE id = 1")).fetchone()
    return bool(row[0]) if row else False


def set_paused(engine, paused):
    # updated_at uses Python's clock (not Postgres's now()) to stay
    # consistent with placed_at / incidents / risk_snapshots, all of which
    # are timestamped by the app, not the DB server.
    with engine.begin() as cx:
        cx.execute(text("""INSERT INTO stream_control (id, paused, updated_at)
                           VALUES (1, :p, :ts)
                           ON CONFLICT (id) DO UPDATE SET paused = :p, updated_at = :ts"""),
                  {"p": paused, "ts": datetime.now()})
