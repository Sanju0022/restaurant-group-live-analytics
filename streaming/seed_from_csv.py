"""
One-time bootstrap: load the existing 12-month static dataset (dataset/*.csv)
into Postgres as historical baseline, so the live dashboard has 12 months of
context the moment it starts up. producer.py then appends new rows on top.

Run once, after `docker compose up -d`:
    python streaming/seed_from_csv.py
Safe to re-run: it wipes and reloads the seeded tables (source='history'
orders are removed and reinserted; anything the producer already streamed,
source='live', is left untouched).
"""
import os
import sys

import pandas as pd
from sqlalchemy import text

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config as C  # noqa: E402
from streaming.db import get_engine  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(ROOT, "dataset")

INT_COLS = {
    "customers": ["referred_by_flag", "churned"],
    "restaurants": ["seating_capacity", "is_cloud_kitchen"],
    "menu_items": ["is_veg"],
    "orders": ["item_count", "party_size", "rating_food", "rating_delivery", "is_ramadan"],
    "order_items": ["quantity"],
    "meal_plan_subscriptions": ["meals_per_week", "weeks_active"],
}


def to_nullable_int(df, table):
    for col in INT_COLS.get(table, []):
        if col in df.columns:
            df[col] = df[col].astype("Int64")
    return df


def main():
    engine = get_engine()

    zones = pd.read_csv(f"{DATA_DIR}/zones.csv")
    restaurants = pd.read_csv(f"{DATA_DIR}/restaurants.csv", parse_dates=["opened_date"])
    cap = {r["restaurant_id"]: r["kitchen_capacity"] for r in C.RESTAURANTS}
    restaurants["kitchen_capacity"] = restaurants.restaurant_id.map(cap)
    restaurants = to_nullable_int(restaurants, "restaurants")

    menu_items = pd.read_csv(f"{DATA_DIR}/menu_items.csv")
    menu_items = to_nullable_int(menu_items, "menu_items")

    customers = pd.read_csv(f"{DATA_DIR}/customers.csv", parse_dates=["signup_date"])
    customers = to_nullable_int(customers, "customers")

    orders = pd.read_csv(f"{DATA_DIR}/orders.csv",
                         parse_dates=["placed_at", "prep_completed_at", "delivered_at"])
    # dataset/orders.csv deliberately contains ~60 duplicated order_id rows as
    # injected "dirt" for the course's data-cleaning exercise (see generate.py
    # inject_dirt); app.py's load_data() drops them the same way.
    orders = orders.drop_duplicates().drop_duplicates(subset="order_id", keep="first")
    orders = to_nullable_int(orders, "orders")
    orders["source"] = "history"

    order_items = pd.read_csv(f"{DATA_DIR}/order_items.csv")
    order_items = to_nullable_int(order_items, "order_items")
    order_items = order_items[order_items.order_id.isin(orders.order_id)]

    subs = pd.read_csv(f"{DATA_DIR}/meal_plan_subscriptions.csv",
                       parse_dates=["start_date", "end_date"])
    subs = to_nullable_int(subs, "meal_plan_subscriptions")

    with engine.begin() as cx:
        print("Clearing previously seeded history...")
        cx.execute(text("DELETE FROM order_items WHERE order_id IN "
                        "(SELECT order_id FROM orders WHERE source = 'history')"))
        cx.execute(text("DELETE FROM orders WHERE source = 'history'"))
        cx.execute(text("DELETE FROM meal_plan_subscriptions"))
        cx.execute(text("DELETE FROM menu_items"))
        cx.execute(text("DELETE FROM customers"))
        cx.execute(text("DELETE FROM restaurants"))
        cx.execute(text("DELETE FROM zones"))

    loads = [
        ("zones", zones), ("restaurants", restaurants), ("menu_items", menu_items),
        ("customers", customers), ("orders", orders), ("order_items", order_items),
        ("meal_plan_subscriptions", subs),
    ]
    for name, df in loads:
        df.to_sql(name, engine, if_exists="append", index=False, chunksize=5000, method="multi")
        print(f"  seeded {name:28s} {len(df):>7,} rows")

    print("Done. Historical baseline is live in Postgres.")


if __name__ == "__main__":
    main()
