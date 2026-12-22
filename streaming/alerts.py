"""
Fuzzy-logic operational alert engine for the Executive tab.

For each metric (late deliveries, cancellations, rating drop, demand vs
baseline, kitchen load) we don't threshold with a hard cutoff — a 19% late
rate and a 21% late rate shouldn't flip between "fine" and "alarm". Instead
each raw metric is first squashed to a 0..1 "badness" score, then passed
through overlapping trapezoidal membership functions (skfuzzy) for
Low / Medium / High / Critical, and defuzzified (centroid) into a single
0-100 risk score. The five per-metric scores are combined into one overall
Executive risk index the same way.
"""
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import skfuzzy as fuzz
from sqlalchemy import text

RISK_LEVELS = ["Low", "Medium", "High", "Critical"]
RISK_CENTERS = {"Low": 12.5, "Medium": 37.5, "High": 62.5, "Critical": 87.5}
UNIVERSE = np.linspace(0, 1, 101)

# trapezoid (a,b,c,d) breakpoints per metric, on that metric's own 0..1 badness scale
BREAKPOINTS = {
    "late_rate": {"Low": (0, 0, .05, .15), "Medium": (.05, .15, .20, .30),
                 "High": (.20, .30, .40, .55), "Critical": (.40, .55, 1, 1)},
    "cancel_rate": {"Low": (0, 0, .03, .06), "Medium": (.03, .06, .09, .14),
                    "High": (.09, .14, .20, .30), "Critical": (.20, .30, 1, 1)},
    "rating_drop": {"Low": (0, 0, .05, .15), "Medium": (.05, .15, .30, .45),
                    "High": (.30, .45, .60, .80), "Critical": (.60, .80, 1, 1)},
    "volume_drop": {"Low": (0, 0, .10, .20), "Medium": (.10, .20, .30, .45),
                    "High": (.30, .45, .60, .80), "Critical": (.60, .80, 1, 1)},
    "kitchen_load": {"Low": (0, 0, .15, .30), "Medium": (.15, .30, .45, .60),
                     "High": (.45, .60, .75, .90), "Critical": (.75, .90, 1, 1)},
}

METRIC_LABEL = {
    "late_rate": "Late deliveries", "cancel_rate": "Cancellations / refunds",
    "rating_drop": "Rating drop vs baseline", "volume_drop": "Order volume vs baseline",
    "kitchen_load": "Kitchen load",
}
WEIGHTS = {"late_rate": .25, "cancel_rate": .25, "rating_drop": .15,
          "volume_drop": .15, "kitchen_load": .20}


def _bucket(score):
    if score < 25:
        return "Low"
    if score < 50:
        return "Medium"
    if score < 75:
        return "High"
    return "Critical"


def fuzzy_score(metric, badness):
    badness = float(np.clip(badness, 0, 1))
    mus = {}
    for lvl, pts in BREAKPOINTS[metric].items():
        mf = fuzz.trapmf(UNIVERSE, pts)
        mus[lvl] = float(fuzz.interp_membership(UNIVERSE, mf, badness))
    den = sum(mus.values()) or 1e-9
    score = sum(mus[l] * RISK_CENTERS[l] for l in RISK_LEVELS) / den
    return score, _bucket(score), mus


def compute_metrics(engine, lookback_minutes=20):
    now = datetime.now()
    since = now - timedelta(minutes=lookback_minutes)

    recent = pd.read_sql(text("""
        SELECT o.order_status, o.order_channel, o.placed_at, o.delivered_at,
               o.distance_km, o.rating_food, o.rating_delivery, o.restaurant_id,
               r.kitchen_capacity
        FROM orders o JOIN restaurants r ON r.restaurant_id = o.restaurant_id
        WHERE o.source = 'live' AND o.placed_at >= :since
    """), engine, params={"since": since})

    hist_hour = pd.read_sql(text("""
        SELECT EXTRACT(DOW FROM placed_at)::int AS dow,
               EXTRACT(HOUR FROM placed_at)::int AS hour, COUNT(*) AS n
        FROM orders WHERE source = 'history' GROUP BY 1, 2
    """), engine)
    hist_days = pd.read_sql(text("""
        SELECT EXTRACT(DOW FROM placed_at)::int AS dow, COUNT(DISTINCT DATE(placed_at)) AS n_days
        FROM orders WHERE source = 'history' GROUP BY 1
    """), engine)
    hist_rating = pd.read_sql(text("""
        SELECT AVG(rating_food) AS r FROM orders WHERE source = 'history' AND rating_food IS NOT NULL
    """), engine)

    n_recent = len(recent)
    dow, hour = now.weekday(), now.hour

    # baseline expected order count for this lookback window, from 12mo history
    row_h = hist_hour[(hist_hour.dow == dow) & (hist_hour.hour == hour)]
    row_d = hist_days[hist_days.dow == dow]
    if len(row_h) and len(row_d) and row_d.n_days.iloc[0] > 0:
        per_hour = row_h.n.iloc[0] / row_d.n_days.iloc[0]
        baseline_expected = max(per_hour * (lookback_minutes / 60.0), 0.5)
    else:
        baseline_expected = max(n_recent, 0.5)

    baseline_rating = float(hist_rating.r.iloc[0]) if hist_rating.r.iloc[0] is not None else 4.0

    m = {}
    if n_recent >= 5:
        deliv = recent[recent.order_channel == "delivery"].copy()
        completed_deliv = deliv[deliv.delivered_at.notna()]
        if len(completed_deliv) >= 3:
            total_min = (pd.to_datetime(completed_deliv.delivered_at)
                        - pd.to_datetime(completed_deliv.placed_at)).dt.total_seconds() / 60
            promised = 25 + 1.9 * completed_deliv.distance_km.fillna(8.0)
            late = (total_min - promised) > 10
            m["late_rate"] = float(late.mean())
        else:
            m["late_rate"] = 0.0

        m["cancel_rate"] = float(recent.order_status.isin(["cancelled", "refunded"]).mean())

        ratings = pd.concat([recent.rating_food, recent.rating_delivery]).dropna()
        if len(ratings) >= 3:
            drop = max(0.0, baseline_rating - ratings.mean())
            m["rating_drop"] = float(np.clip(drop / 2.0, 0, 1))
        else:
            m["rating_drop"] = 0.0

        ratio = n_recent / baseline_expected
        m["volume_drop"] = float(np.clip(1 - ratio, 0, 1)) if ratio < 1 else 0.0

        by_rest = recent.groupby("restaurant_id").agg(n=("restaurant_id", "size"),
                                                       cap=("kitchen_capacity", "first"))
        by_rest["ratio"] = by_rest.n / (by_rest.cap * (lookback_minutes / 60.0)).clip(lower=0.5)
        worst_ratio = float(by_rest.ratio.max()) if len(by_rest) else 0.0
        m["kitchen_load"] = float(np.clip((worst_ratio - 0.6) / 1.4, 0, 1))
        low_data = False
    else:
        m = {k: 0.0 for k in BREAKPOINTS}
        low_data = True

    return dict(metrics=m, n_recent=n_recent, baseline_expected=baseline_expected,
               low_data=low_data, since=since, now=now, recent=recent)


def evaluate(engine, lookback_minutes=20):
    ctx = compute_metrics(engine, lookback_minutes)
    cards = []
    weighted_sum, weight_total = 0.0, 0.0
    for metric, badness in ctx["metrics"].items():
        score, bucket, mus = fuzzy_score(metric, badness)
        cards.append(dict(metric=metric, label=METRIC_LABEL[metric], badness=badness,
                          score=score, level=bucket, memberships=mus))
        weighted_sum += score * WEIGHTS[metric]
        weight_total += WEIGHTS[metric]
    overall_score = weighted_sum / weight_total if weight_total else 0.0
    overall_level = _bucket(overall_score) if not ctx["low_data"] else "Low"
    cards.sort(key=lambda c: -c["score"])

    with engine.begin() as cx:
        active = cx.execute(text("""SELECT kind, restaurant_id, started_at, ends_at, description
                                    FROM incidents WHERE ends_at >= :now ORDER BY started_at DESC"""),
                            {"now": ctx["now"]}).fetchall()
    incidents = [dict(kind=a[0], restaurant_id=a[1], started_at=a[2], ends_at=a[3], description=a[4])
                for a in active]

    _record_snapshot(engine, ctx["now"], overall_score, overall_level, ctx["metrics"])

    return dict(overall_score=overall_score, overall_level=overall_level, cards=cards,
               n_recent=ctx["n_recent"], baseline_expected=round(ctx["baseline_expected"], 1),
               low_data=ctx["low_data"], since=ctx["since"], now=ctx["now"], incidents=incidents)


def _record_snapshot(engine, now, overall_score, overall_level, metrics, min_interval_sec=15):
    """Throttled write to risk_snapshots so the Executive tab can chart the
    risk index over time without the table growing unbounded (evaluate() is
    called on every dashboard refresh, every few seconds)."""
    with engine.begin() as cx:
        last = cx.execute(text("SELECT ts FROM risk_snapshots ORDER BY ts DESC LIMIT 1")).fetchone()
        if last and (now - last[0]).total_seconds() < min_interval_sec:
            return
        cx.execute(text("""INSERT INTO risk_snapshots
                           (ts, overall_score, overall_level, late_rate, cancel_rate,
                            rating_drop, volume_drop, kitchen_load)
                           VALUES (:ts, :score, :level, :late, :cancel, :rating, :volume, :kitchen)"""),
                  dict(ts=now, score=overall_score, level=overall_level,
                       late=metrics.get("late_rate"), cancel=metrics.get("cancel_rate"),
                       rating=metrics.get("rating_drop"), volume=metrics.get("volume_drop"),
                       kitchen=metrics.get("kitchen_load")))


def history(engine, minutes=60):
    """Risk index snapshots over the trailing window, oldest first."""
    since = datetime.now() - timedelta(minutes=minutes)
    return pd.read_sql(text("""SELECT ts, overall_score, overall_level FROM risk_snapshots
                               WHERE ts >= :since ORDER BY ts"""), engine, params={"since": since})
