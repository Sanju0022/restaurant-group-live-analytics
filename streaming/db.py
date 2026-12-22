"""Shared Postgres connection for the streaming scripts and app_live.py."""
import os
from sqlalchemy import create_engine

DEFAULT_URL = "postgresql+psycopg2://saffron:saffron_local_dev@localhost:5432/saffron_live"


def get_engine():
    url = os.environ.get("DATABASE_URL", DEFAULT_URL)
    return create_engine(url, pool_pre_ping=True)
