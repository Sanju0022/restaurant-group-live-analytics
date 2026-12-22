"""
Streaming producer — continuously synthesizes new "live" orders and appends
them to Postgres in small batches, using the same demand model (time-of-day
curves, zone affinity, basket composition, pricing) as the original
generate.py/config.py, but keyed to the *actual current wall-clock time* so
the dashboard shows genuinely live activity while you watch it.

Every so often it also injects a random operational incident (courier delay,
kitchen overload, or a cancellation spike) at one restaurant for a few
minutes, so the fuzzy-logic alert engine on the Executive tab has real signal
to react to during a demo.

Prereqs: `docker compose up -d` and `python streaming/seed_from_csv.py` once.

Run:
    python streaming/producer.py
Stop with Ctrl+C. Tune pace with the TICK_SECONDS env var (default 6s ≈
"medium" — a steady trickle of orders you can watch land, not real-time slow
and not a firehose).
"""
import math
import os
import random
import sys
import time
from datetime import datetime, timedelta

import numpy as np
from sqlalchemy import text

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config as C  # noqa: E402
from streaming.db import get_engine  # noqa: E402
from streaming import incident_ctl, stream_ctl  # noqa: E402

TICK_SECONDS = float(os.environ.get("TICK_SECONDS", 6))
MEAN_ORDERS_PER_TICK = float(os.environ.get("MEAN_ORDERS_PER_TICK", 0.9))
INCIDENT_CHANCE_PER_TICK = 0.015

RID_LIST = [r["restaurant_id"] for r in C.RESTAURANTS]
REST_BY_ID = {r["restaurant_id"]: r for r in C.RESTAURANTS}


# ---------------------------------------------------------------- geometry
def haversine(a1, o1, a2, o2):
    R = 6371.0
    p1, p2 = math.radians(a1), math.radians(a2)
    dp, dl = math.radians(a2 - a1), math.radians(o2 - o1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(h))


ZONE_DIST = {z: {rid: haversine(C.ZONES[z][0], C.ZONES[z][1],
                                REST_BY_ID[rid]["lat"], REST_BY_ID[rid]["lon"])
                 for rid in RID_LIST} for z in C.ZONES}
NEAR_ZONES = {rid: [z for z in C.ZONES if ZONE_DIST[z][rid] <= C.DELIVERY_RADIUS[rid]]
             for rid in RID_LIST}


def zone_affinity():
    aff = {}
    for z in C.ZONES:
        w = {}
        for rid in RID_LIST:
            r = REST_BY_ID[rid]
            d = ZONE_DIST[z][rid]
            scale, cutoff = (3.2, 11.0) if r["is_cloud_kitchen"] else (6.5, 26.0)
            w[rid] = (0.0 if d > cutoff else math.exp(-d / scale)) * r["share"]
        tot = sum(w.values()) or 1.0
        aff[z] = {k: v / tot for k, v in w.items()}
    return aff


ZONE_AFF = zone_affinity()


# ---------------------------------------------------------------- menu
def build_menu():
    out = {}
    for rid, rows in C.MENU.items():
        mult = REST_BY_ID[rid]["price_mult"]
        items = []
        for i, (name, cuisine, cat, base, veg, prep, pop, tags) in enumerate(rows, 1):
            price = float(round(base * mult * C.PRICE_SCALE))
            ratio = (C.COST_RATIO_SEAFOOD if "seafood" in tags else
                     C.COST_RATIO_PREMIUM if "premium" in tags else C.COST_RATIO[cat])
            items.append(dict(item_id=f"{rid}_I{i:03d}", cuisine=cuisine, category=cat,
                              price=price, cost=round(price * ratio * random.uniform(.92, 1.08), 2),
                              prep=prep, pop=pop ** 1.35, tags=set(tags)))
        out[rid] = items
    return out


MENU = build_menu()


def pick_basket(rid, hour, channel, party):
    items = MENU[rid]
    mains = [it for it in items if it["category"] == "main"]
    if channel == "dine_in":
        n_main = max(1, round(party * random.uniform(.55, .85)))
    elif channel == "pickup":
        n_main = 1 if random.random() < .65 else 2
    else:
        n_main = random.choices([1, 2, 3], weights=[.64, .29, .07])[0]

    chosen = random.choices(mains, weights=[it["pop"] for it in mains], k=1)
    first = chosen[0]
    while len(chosen) < n_main:
        rest = [it for it in mains if it["item_id"] not in {c["item_id"] for c in chosen}]
        if not rest:
            break
        w = [it["pop"] * (1.0 if it["cuisine"] == first["cuisine"] else .10) for it in rest]
        chosen.append(random.choices(rest, weights=w, k=1)[0])

    seen, boost = set(), {it["item_id"]: 1.0 for it in items}
    for c in chosen:
        for t in c["tags"]:
            if t in seen:
                continue
            seen.add(t)
            for comp, mult in C.AFFINITY.get(t, {}).items():
                for it in items:
                    if comp in it["tags"]:
                        boost[it["item_id"]] *= mult
    for it in items:
        if it["category"] == "dessert":
            boost[it["item_id"]] *= 2.6 if (hour >= 19 or hour <= 2) else .55
        if channel == "dine_in" and it["category"] == "beverage":
            boost[it["item_id"]] *= 1.8

    base = {"dine_in": 1.15, "pickup": 0.55, "delivery": 0.75}[channel]
    n_extra = min(np.random.poisson(base), 5)
    chosen_ids = {c["item_id"] for c in chosen}
    pool = [it for it in items if it["item_id"] not in chosen_ids]
    w = [it["pop"] * boost[it["item_id"]] * (0.18 if it["category"] == "main" else 1.0) for it in pool]
    if n_extra > 0 and pool and sum(w) > 0:
        chosen += random.choices(pool, weights=w, k=min(n_extra, len(pool)))
    qty = [1 if random.random() < .87 else random.randint(2, 3) for _ in chosen]
    return chosen, qty


# ---------------------------------------------------------------- demand shape
def hour_weight(rid, hour):
    hb = C.HOURLY_BASE[rid]
    if hour in hb:
        return hb[hour]
    if hour == 0:
        return hb[24]
    return 0.10  # 1am-9am: essentially closed, just a trickle


def tick_lambda(now):
    dow = C.DOW_MULT[now.weekday()]
    hrs = list(range(10, 25))
    mean_hb = np.mean([np.mean([C.HOURLY_BASE[r][h] for r in RID_LIST]) for h in hrs])
    cur = np.mean([hour_weight(r, now.hour) for r in RID_LIST])
    return MEAN_ORDERS_PER_TICK * (cur / mean_hb) * dow


# ---------------------------------------------------------------- incidents
# Incidents are read from Postgres each tick (streaming.incident_ctl), not
# kept in a local list — so an incident triggered from app_live.py's sidebar
# actually affects the orders generated here, and active incidents survive
# a producer restart.
def incident_for(rid, active, kind):
    return any(i["restaurant_id"] == rid and i["kind"] == kind for i in active)


# ---------------------------------------------------------------- pruning
def prune_old_live_data(engine, keep_hours=6):
    """Keep the live tables bounded during long-running demos."""
    cutoff = datetime.now() - timedelta(hours=keep_hours)
    with engine.begin() as cx:
        cx.execute(text("""DELETE FROM order_items WHERE order_id IN
                           (SELECT order_id FROM orders WHERE source='live' AND placed_at < :cutoff)"""),
                  {"cutoff": cutoff})
        result = cx.execute(text("DELETE FROM orders WHERE source='live' AND placed_at < :cutoff"),
                            {"cutoff": cutoff})
        cx.execute(text("DELETE FROM incidents WHERE ends_at < :cutoff"), {"cutoff": cutoff})
    if result.rowcount:
        print(f"  (pruned {result.rowcount} live order(s) older than {keep_hours}h)")


# ---------------------------------------------------------------- order synthesis
def make_order(now, order_id, customers, active_incidents):
    rid = random.choices(RID_LIST, weights=[hour_weight(r, now.hour) * REST_BY_ID[r]["share"]
                                            for r in RID_LIST], k=1)[0]
    r = REST_BY_ID[rid]
    cust = random.choice(customers)
    zone = cust["home_zone"]

    di, pu, dl = r["channel_mix"]
    dist_home = ZONE_DIST.get(zone, {}).get(rid, 10.0)
    wl = dl * math.exp(-max(0.0, dist_home - 7.0) / 3.5)
    wd, wp = di, pu
    if dist_home > 10:
        wd *= 1.4
        wp *= 1.15
    if now.hour >= 23 or now.hour < 6:
        wl *= 1.9
        wd *= .35
    tot = wd + wp + wl or 1.0
    channel = random.choices(["dine_in", "pickup", "delivery"], weights=[wd / tot, wp / tot, wl / tot], k=1)[0]

    party = None
    if channel == "dine_in":
        party = random.choices([1, 2, 3, 4, 5, 6, 8], weights=[.06, .34, .19, .22, .09, .07, .03])[0]

    picks, qty = pick_basket(rid, now.hour, channel, party or 1)
    subtotal = sum(p["price"] * q for p, q in zip(picks, qty))
    max_prep = max(p["prep"] for p in picks)

    lm = 1.0
    if incident_for(rid, active_incidents, "kitchen_overload"):
        lm = 2.2
    kitchen = np.clip((r["base_prep"] * .35 + max_prep * .45 + 1.4 * (len(picks) - 1))
                      * lm * np.random.lognormal(0, .19), 5, 150)
    confirm = np.clip(np.random.gamma(2.0, .9), .3, 12)

    zone_dl = dist = rider = None
    fee = 0.0
    if channel == "delivery":
        zone_dl = zone if random.random() < .88 else random.choice(NEAR_ZONES.get(rid, [zone]))
        dist = float(round(max(.5, ZONE_DIST.get(zone_dl, {}).get(rid, 8.0) * 1.30 * np.random.lognormal(0, .11)
                               + random.uniform(.4, 1.3)), 2))
        sp = 26.0
        if now.hour in (13, 14, 19, 20, 21):
            sp *= .74
        if now.weekday() in (4, 5):
            sp *= .90
        rider = dist / sp * 60 * np.random.lognormal(0, .19) + np.random.gamma(2.6, 2.6)
        if incident_for(rid, active_incidents, "courier_delay"):
            rider = rider * random.uniform(1.8, 3.0) + np.random.gamma(2.0, 8.0)
        rider = float(np.clip(rider, 4, 220))
        fee = 0.0 if subtotal > 120 else float(round(np.clip(4 + dist * .85, 4, 20), 1))

    promo, disc = None, 0.0
    if random.random() < .18:
        promo = random.choices(C.PROMO_CODES, weights=[.18, .20, .16, .10, .18, .18])[0]
        pct = {"WELCOME25": .25, "FLAT20": .20, "WEEKEND15": .15,
               "RAMADAN30": .30, "LOYAL10": .10, "APPONLY15": .15}[promo]
        disc = round(min(subtotal * pct, 55), 2)

    pc = .022 + (.03 if incident_for(rid, active_incidents, "cancellation_spike") else 0)
    pr = .013 + (.05 if incident_for(rid, active_incidents, "cancellation_spike") else 0)
    u = random.random()
    status = "cancelled" if u < pc else "refunded" if u < pc + pr else "completed"

    late = 0.0
    if channel == "delivery" and dist is not None:
        late = max(0.0, (confirm + kitchen + rider) - (25 + dist * 1.9))
    fs = 4.02 - .55 * max(0.0, kitchen - (r["base_prep"] + 6)) / 7.0 + random.gauss(0, 1.08)
    ds = 4.40 - late / 6.5 + random.gauss(0, .80) if channel == "delivery" else None
    if status != "completed":
        fs -= 1.6
        if ds is not None:
            ds -= 1.9
    clamp = lambda x: int(np.clip(round(x), 1, 5))
    f_r, d_r = None, None
    if random.random() < .55:
        f_r = clamp(fs)
        d_r = clamp(ds) if ds is not None else None

    placed = now
    prep_done = placed + timedelta(minutes=float(confirm + kitchen)) if status != "cancelled" else None
    delivered = (prep_done + timedelta(minutes=float(rider))
                if (channel == "delivery" and status != "cancelled") else None)

    order = dict(
        order_id=order_id, customer_id=cust["customer_id"], restaurant_id=rid, order_channel=channel,
        placed_at=placed, prep_completed_at=prep_done, delivered_at=delivered,
        item_count=int(sum(qty)), subtotal_aed=round(subtotal, 2), promo_code=promo,
        discount_aed=disc, delivery_fee_aed=fee, order_total_aed=round(subtotal - disc + fee, 2),
        payment_method=random.choices(C.PAYMENTS, weights=C.PAY_WEIGHTS)[0],
        delivery_zone=zone_dl, distance_km=dist, party_size=party, order_status=status,
        rating_food=f_r, rating_delivery=d_r, is_ramadan=0, source="live",
    )
    items = [dict(order_item_id=f"{order_id}I{i+1}", order_id=order_id, item_id=p["item_id"],
                  quantity=q, line_amount_aed=round(p["price"] * q, 2))
            for i, (p, q) in enumerate(zip(picks, qty))]
    return order, items


def next_seq(engine):
    with engine.begin() as cx:
        row = cx.execute(text("SELECT order_id FROM orders WHERE source='live' "
                              "ORDER BY order_id DESC LIMIT 1")).fetchone()
    if row is None:
        return 1
    return int(row[0][1:8]) + 1


def write_batch(engine, orders, items):
    with engine.begin() as cx:
        cx.execute(text("""INSERT INTO orders (order_id, customer_id, restaurant_id, order_channel,
                           placed_at, prep_completed_at, delivered_at, item_count, subtotal_aed,
                           promo_code, discount_aed, delivery_fee_aed, order_total_aed, payment_method,
                           delivery_zone, distance_km, party_size, order_status, rating_food,
                           rating_delivery, is_ramadan, source)
                           VALUES (:order_id,:customer_id,:restaurant_id,:order_channel,:placed_at,
                           :prep_completed_at,:delivered_at,:item_count,:subtotal_aed,:promo_code,
                           :discount_aed,:delivery_fee_aed,:order_total_aed,:payment_method,
                           :delivery_zone,:distance_km,:party_size,:order_status,:rating_food,
                           :rating_delivery,:is_ramadan,:source)"""), orders)
        if items:
            cx.execute(text("""INSERT INTO order_items (order_item_id, order_id, item_id, quantity,
                               line_amount_aed) VALUES (:order_item_id,:order_id,:item_id,:quantity,
                               :line_amount_aed)"""), items)


PRUNE_EVERY_N_TICKS = max(1, int(300 / TICK_SECONDS))  # ~ every 5 minutes


def load_customers(engine):
    with engine.begin() as cx:
        rows = cx.execute(text("SELECT customer_id, home_zone FROM customers")).fetchall()
    return [dict(customer_id=c, home_zone=z) for c, z in rows]


def tick(engine, customers, seq):
    """One tick: maybe start an incident, generate orders, write them. Returns new seq."""
    now = datetime.now()
    active_incidents = incident_ctl.active(engine, now)
    if len(active_incidents) < 2 and random.random() < INCIDENT_CHANCE_PER_TICK:
        rid = random.choice(RID_LIST)
        inc = incident_ctl.trigger(engine, rid, REST_BY_ID[rid]["name"])
        print(f"  !! incident started: {inc['description']}")
        active_incidents = incident_ctl.active(engine, now)

    n = np.random.poisson(max(tick_lambda(now), 0.0))
    orders, items = [], []
    for _ in range(n):
        oid = f"L{seq:07d}"
        seq += 1
        o, its = make_order(now, oid, customers, active_incidents)
        orders.append(o)
        items.extend(its)
    if orders:
        write_batch(engine, orders, items)
        tag = f"  ({len(active_incidents)} active incident(s))" if active_incidents else ""
        print(f"[{now:%H:%M:%S}] +{len(orders)} order(s){tag}")
    return seq


def main():
    engine = get_engine()
    customers = load_customers(engine)
    if not customers:
        print("No customers in the database yet - run `python streaming/seed_from_csv.py` first.")
        return
    seq = next_seq(engine)

    print(f"Streaming started - tick={TICK_SECONDS:g}s, mean~{MEAN_ORDERS_PER_TICK:g} orders/tick "
         f"at typical hours. Ctrl+C to stop.")
    n_ticks = 0
    was_paused = False
    while True:
        try:
            if stream_ctl.is_paused(engine):
                if not was_paused:
                    print("  || streaming paused - no new orders until resumed")
                    was_paused = True
                time.sleep(TICK_SECONDS)
                continue
            if was_paused:
                print("  |> streaming resumed")
                was_paused = False

            seq = tick(engine, customers, seq)
            n_ticks += 1
            if n_ticks % PRUNE_EVERY_N_TICKS == 0:
                prune_old_live_data(engine)
        except KeyboardInterrupt:
            raise
        except Exception as e:
            # Transient DB hiccup (container restarted, network blip, ...) - log
            # and keep the loop alive rather than letting one bad tick kill the
            # whole streamer. pool_pre_ping on the engine handles stale
            # connections on the next attempt.
            print(f"  !! tick failed ({type(e).__name__}: {e}) - retrying in 5s")
            time.sleep(5)
            continue

        time.sleep(TICK_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopped.")
