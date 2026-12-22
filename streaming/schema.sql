-- Schema for the live/streaming version of the Saffron Group dataset.
-- Historical rows (seed_from_csv.py) and live rows (producer.py) share
-- these same tables; they're told apart purely by placed_at.

CREATE TABLE IF NOT EXISTS zones (
    zone                TEXT PRIMARY KEY,
    latitude            DOUBLE PRECISION,
    longitude           DOUBLE PRECISION,
    population_weight   DOUBLE PRECISION,
    affluence_index     DOUBLE PRECISION
);

CREATE TABLE IF NOT EXISTS restaurants (
    restaurant_id           TEXT PRIMARY KEY,
    restaurant_name         TEXT,
    zone                    TEXT REFERENCES zones(zone),
    latitude                DOUBLE PRECISION,
    longitude               DOUBLE PRECISION,
    price_tier              TEXT,
    seating_capacity        INTEGER,
    is_cloud_kitchen        INTEGER,
    opened_date             DATE,
    meal_plan_menu_variant  TEXT,
    kitchen_capacity        INTEGER
);

CREATE TABLE IF NOT EXISTS menu_items (
    item_id         TEXT PRIMARY KEY,
    restaurant_id   TEXT REFERENCES restaurants(restaurant_id),
    item_name       TEXT,
    cuisine         TEXT,
    category        TEXT,
    is_veg          INTEGER,
    price_aed       DOUBLE PRECISION,
    item_cost_aed   DOUBLE PRECISION,
    prep_time_min   DOUBLE PRECISION
);

CREATE TABLE IF NOT EXISTS customers (
    customer_id           TEXT PRIMARY KEY,
    signup_date            DATE,
    home_zone               TEXT REFERENCES zones(zone),
    age_band                 TEXT,
    acquisition_channel      TEXT,
    referred_by_flag         INTEGER,
    preferred_platform       TEXT,
    churned                  INTEGER
);

CREATE TABLE IF NOT EXISTS meal_plan_subscriptions (
    sub_id               TEXT PRIMARY KEY,
    customer_id          TEXT REFERENCES customers(customer_id),
    restaurant_id        TEXT REFERENCES restaurants(restaurant_id),
    plan_type            TEXT,
    meals_per_week       INTEGER,
    price_per_week_aed   DOUBLE PRECISION,
    start_date           DATE,
    end_date             DATE,
    status               TEXT,
    menu_variant         TEXT,
    weeks_active         INTEGER,
    revenue_aed          DOUBLE PRECISION,
    cancellation_reason  TEXT
);

CREATE TABLE IF NOT EXISTS orders (
    order_id             TEXT PRIMARY KEY,
    customer_id          TEXT REFERENCES customers(customer_id),
    restaurant_id        TEXT REFERENCES restaurants(restaurant_id),
    order_channel        TEXT,
    placed_at            TIMESTAMP NOT NULL,
    prep_completed_at    TIMESTAMP,
    delivered_at         TIMESTAMP,
    item_count           INTEGER,
    subtotal_aed         DOUBLE PRECISION,
    promo_code           TEXT,
    discount_aed         DOUBLE PRECISION,
    delivery_fee_aed     DOUBLE PRECISION,
    order_total_aed      DOUBLE PRECISION,
    payment_method       TEXT,
    delivery_zone        TEXT,
    distance_km          DOUBLE PRECISION,
    party_size           INTEGER,
    order_status         TEXT,
    rating_food          INTEGER,
    rating_delivery      INTEGER,
    is_ramadan           INTEGER,
    source                TEXT NOT NULL DEFAULT 'live'   -- 'history' (seeded) or 'live' (streamed)
);

CREATE INDEX IF NOT EXISTS idx_orders_placed_at ON orders (placed_at);
CREATE INDEX IF NOT EXISTS idx_orders_restaurant ON orders (restaurant_id);
CREATE INDEX IF NOT EXISTS idx_orders_source ON orders (source);

CREATE TABLE IF NOT EXISTS order_items (
    order_item_id   TEXT PRIMARY KEY,
    order_id        TEXT REFERENCES orders(order_id),
    item_id         TEXT REFERENCES menu_items(item_id),
    quantity        INTEGER,
    line_amount_aed DOUBLE PRECISION
);

CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items (order_id);

-- Logs incidents the producer injects (courier delays, kitchen overloads, ...)
-- so the dashboard can explain *why* an alert fired, not just that it did.
CREATE TABLE IF NOT EXISTS incidents (
    incident_id     SERIAL PRIMARY KEY,
    kind            TEXT NOT NULL,
    restaurant_id   TEXT REFERENCES restaurants(restaurant_id),
    started_at      TIMESTAMP NOT NULL,
    ends_at         TIMESTAMP NOT NULL,
    description     TEXT
);

CREATE INDEX IF NOT EXISTS idx_incidents_window ON incidents (started_at, ends_at);

-- One row per fuzzy-alert evaluation (alerts.evaluate, throttled to roughly
-- once every 15s) so the Executive tab can chart the risk index over time
-- instead of only ever showing the current snapshot.
CREATE TABLE IF NOT EXISTS risk_snapshots (
    snapshot_id     SERIAL PRIMARY KEY,
    ts              TIMESTAMP NOT NULL,
    overall_score   DOUBLE PRECISION NOT NULL,
    overall_level   TEXT NOT NULL,
    late_rate       DOUBLE PRECISION,
    cancel_rate     DOUBLE PRECISION,
    rating_drop     DOUBLE PRECISION,
    volume_drop     DOUBLE PRECISION,
    kitchen_load    DOUBLE PRECISION
);

CREATE INDEX IF NOT EXISTS idx_risk_snapshots_ts ON risk_snapshots (ts);

-- Single-row pause/resume switch for the streamer, shared between
-- streaming/producer.py and app_live.py's sidebar toggle (streaming/stream_ctl.py).
CREATE TABLE IF NOT EXISTS stream_control (
    id          SMALLINT PRIMARY KEY DEFAULT 1,
    paused      BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at  TIMESTAMP NOT NULL DEFAULT now(),
    CHECK (id = 1)
);

INSERT INTO stream_control (id, paused) VALUES (1, FALSE) ON CONFLICT (id) DO NOTHING;
