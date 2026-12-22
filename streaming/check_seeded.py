"""Prints the number of seeded historical orders (0 if none / DB unreachable).
Used by start_all.ps1 to decide whether seed_from_csv.py needs to run."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from sqlalchemy import text
from streaming.db import get_engine

if __name__ == "__main__":
    try:
        engine = get_engine()
        with engine.begin() as cx:
            n = cx.execute(text("SELECT count(*) FROM orders WHERE source='history'")).scalar()
        print(n)
    except Exception:
        print(0)
