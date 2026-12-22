"""
Lean 12-month dataset generator for a 4-outlet Dubai restaurant brand.

6 tables, ~85k rows. Orders are exported for 12 months only; three further
months are simulated internally purely to derive the churn label, so the
outcome period is absent from the files and leakage is impossible.

    python generate.py --out ../data2
"""
import argparse, math, os
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import config as C

rng = np.random.default_rng(C.SEED)

DAYS = [C.START_DATE + timedelta(days=i) for i in range(C.N_DAYS_FULL)]
VISIBLE_DAYS = C.N_DAYS


def haversine(a1, o1, a2, o2):
    R = 6371.0
    p1, p2 = math.radians(a1), math.radians(a2)
    dp, dl = math.radians(a2 - a1), math.radians(o2 - o1)
    h = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2 * R * math.asin(math.sqrt(h))


def is_ramadan(d):  return C.RAMADAN[0] <= d <= C.RAMADAN[1]
def is_eid(d):      return C.EID[0] <= d <= C.EID[1]


ZONE_DIST = {z: {r["restaurant_id"]: haversine(C.ZONES[z][0], C.ZONES[z][1], r["lat"], r["lon"])
                 for r in C.RESTAURANTS} for z in C.ZONES}
NEAR_ZONES = {r["restaurant_id"]:
              [z for z in C.ZONES if ZONE_DIST[z][r["restaurant_id"]] <= C.DELIVERY_RADIUS[r["restaurant_id"]]]
              for r in C.RESTAURANTS}


def zone_affinity():
    aff = {}
    for z in C.ZONES:
        w = {}
        for r in C.RESTAURANTS:
            d = ZONE_DIST[z][r["restaurant_id"]]
            scale, cutoff = (3.2, 11.0) if r["is_cloud_kitchen"] else (6.5, 26.0)
            w[r["restaurant_id"]] = (0.0 if d > cutoff else math.exp(-d/scale)) * r["share"]
        tot = sum(w.values()) or 1.0
        aff[z] = {k: v/tot for k, v in w.items()}
    return aff


ZONE_AFF = zone_affinity()


def daily_factor(d):
    f = C.DOW_MULT[d.weekday()]
    m = d.month
    if m in C.SUMMER_MONTHS:
        f *= 0.80 if m in (7, 8) else 0.88
    elif m in (12, 1, 2, 3):
        f *= 1.12
    if is_ramadan(d): f *= 0.86
    if is_eid(d):     f *= 1.85
    f *= 1.12 ** ((d - C.START_DATE).days / 365.25)      # modest growth
    return f


DAY_FACTOR = np.array([daily_factor(d) for d in DAYS])


# ---------------------------------------------------------------- tables
def build_restaurants():
    return pd.DataFrame([dict(
        restaurant_id=r["restaurant_id"], restaurant_name=r["name"], zone=r["zone"],
        latitude=r["lat"], longitude=r["lon"], price_tier=r["price_tier"],
        seating_capacity=r["seating_capacity"], is_cloud_kitchen=int(r["is_cloud_kitchen"]),
        opened_date=r["opened_date"], meal_plan_menu_variant=r["menu_variant"],
    ) for r in C.RESTAURANTS])


def build_menu():
    rows, tags, pop = [], {}, {}
    for rid, items in C.MENU.items():
        mult = next(r["price_mult"] for r in C.RESTAURANTS if r["restaurant_id"] == rid)
        for i, (name, cuisine, cat, base, veg, prep, p, tg) in enumerate(items, 1):
            iid = f"{rid}_I{i:03d}"
            price = float(round(base * mult * C.PRICE_SCALE))
            ratio = (C.COST_RATIO_SEAFOOD if "seafood" in tg
                     else C.COST_RATIO_PREMIUM if "premium" in tg else C.COST_RATIO[cat])
            rows.append(dict(item_id=iid, restaurant_id=rid, item_name=name, cuisine=cuisine,
                             category=cat, is_veg=veg, price_aed=price,
                             item_cost_aed=round(price * ratio * rng.uniform(.92, 1.08), 2),
                             prep_time_min=prep))
            tags[iid] = set(tg); pop[iid] = p
    return pd.DataFrame(rows), tags, pop


def build_customers():
    n = C.N_CUSTOMERS
    zn = list(C.ZONES); zw = np.array([C.ZONES[z][2] for z in zn]); zw = zw/zw.sum()
    zones = rng.choice(zn, n, p=zw)
    signup = []
    for _ in range(n):
        if rng.random() < 0.42:                       # existing base
            signup.append(C.START_DATE - timedelta(days=int(rng.integers(1, 420))))
        else:
            signup.append(C.START_DATE + timedelta(days=int(rng.beta(1.3, 1.1) * (VISIBLE_DAYS - 20))))
    ch = rng.choice(C.ACQ_CHANNELS, n, p=C.ACQ_WEIGHTS)
    ref = (ch == "Referral").astype(int)
    ref[(rng.random(n) < .06) & (ref == 0)] = 1
    ages = rng.choice(C.AGE_BANDS, n, p=C.AGE_WEIGHTS)

    # latent behaviour (not exported)
    engagement = rng.lognormal(0.0, 0.88, n)
    # loyalty: how long they stay interested, driven by channel/referral/age
    ch_eff = pd.Series(ch).map({"Referral": .55, "Organic Search": .35, "Walk-in": .05,
                                "Google Ads": -.05, "Instagram Ads": -.20,
                                "Food Aggregator": -.55}).values
    age_eff = pd.Series(ages).map({"18-24": -.30, "25-34": -.05, "35-44": .12,
                                   "45-54": .25, "55+": .35}).values
    aff_eff = np.array([C.ZONES[z][3] for z in zones]) * .40
    loyalty = 0.9 + ch_eff + age_eff + aff_eff + 0.35*ref + rng.normal(0, .18, n)
    lifespan = np.clip(np.exp(5.30 + 1.40*loyalty + rng.normal(0, .12, n)), 25, 900)

    df = pd.DataFrame(dict(
        customer_id=[f"C{i:05d}" for i in range(1, n+1)],
        signup_date=signup, home_zone=zones, age_band=ages,
        acquisition_channel=ch, referred_by_flag=ref,
        preferred_platform=rng.choice(C.PLATFORMS, n, p=[.34, .32, .16, .18]),
    ))
    basket_pref = np.clip(1.30 - 0.22 * np.log1p(engagement), 0.60, 1.45)
    meta = dict(engagement=engagement, lifespan=lifespan, loyalty=loyalty,
                basket_pref=basket_pref)
    return df, meta


def build_basket_engine(menu, tags, pop):
    eng = {}
    all_tags = set().union(*tags.values())
    for rid in menu.restaurant_id.unique():
        s = menu[menu.restaurant_id == rid].reset_index(drop=True)
        tg = [tags[i] for i in s.item_id]
        eng[rid] = dict(
            ids=s.item_id.values, cat=s.category.values, price=s.price_aed.values,
            prep=s.prep_time_min.values, cuisine=s.cuisine.values,
            pop=np.array([pop[i] for i in s.item_id], float)**1.35, tags=tg,
            tag_mask={t: np.array([t in x for x in tg]) for t in all_tags},
            is_main=(s.category.values == "main"),
            is_bev=(s.category.values == "beverage"),
            is_dessert=(s.category.values == "dessert"),
        )
    return eng


def pick_basket(rid, E, hour, channel, party, size_pref=1.0):
    d = E[rid]
    if channel == "dine_in":
        n_main = max(1, int(round(party * rng.uniform(.55, .85) * size_pref)))
    elif channel == "pickup":
        n_main = 1 if rng.random() < .65 / max(size_pref, .5) else 2
    else:
        n_main = int(rng.choice([1, 2, 3], p=[.64, .29, .07]))
        if size_pref < 0.85 and n_main > 1:
            n_main -= 1
    pool = np.where(d["is_main"])[0]
    mp = d["pop"][pool] / d["pop"][pool].sum()
    first = int(rng.choice(pool, p=mp))
    chosen = [first]
    if n_main > 1:
        rest = pool[pool != first]
        wp = d["pop"][rest] * np.where(d["cuisine"][rest] == d["cuisine"][first], 1.0, .10)
        chosen += list(rng.choice(rest, size=min(n_main-1, len(rest)), replace=False, p=wp/wp.sum()))

    boost = np.ones(len(d["ids"])); seen = set()
    for ci in chosen:
        for t in d["tags"][ci]:
            if t in seen: continue
            seen.add(t)
            for comp, mult in C.AFFINITY.get(t, {}).items():
                m = d["tag_mask"].get(comp)
                if m is not None: boost[m] *= mult
    boost[d["is_dessert"]] *= 2.6 if (hour >= 19 or hour <= 2) else .55
    if channel == "dine_in": boost[d["is_bev"]] *= 1.8

    base = {"dine_in": 1.15, "pickup": 0.55, "delivery": 0.75}[channel]
    scale = (1 + .18*(party-1)) if channel == "dine_in" else 1.0
    n_extra = int(min(rng.poisson(base*scale), 7))

    w = d["pop"] * boost
    if rng.random() < .78:
        same = np.isin(d["cuisine"], [d["cuisine"][c] for c in chosen])
        w = w * np.where(same | d["is_bev"] | d["is_dessert"], 1.0, .06)
    w[d["is_main"]] *= .18
    w[chosen] = 0
    if n_extra and w.sum() > 0:
        chosen += list(rng.choice(len(w), size=min(n_extra, int((w > 0).sum())),
                                  replace=False, p=w/w.sum()))
    return [int(c) for c in chosen]


# ---------------------------------------------------------------- orders
def build_orders(customers, meta, menu, E):
    """Generate the FULL 15 months; the caller exports only the first 12."""
    n = len(customers)
    eng, lifespan = meta["engagement"], meta["lifespan"]
    bpref = meta.get("basket_pref", np.ones(len(customers)))
    zones = customers.home_zone.values
    cust_ids = customers.customer_id.values

    signup_idx = np.array([max(0, (s - C.START_DATE).days) for s in customers.signup_date])
    # calibrate on the exported window; the hidden months come along for free
    target_total = C.ORDERS_PER_REST_DAY * 4 * C.N_DAYS_FULL * 0.82
    lam = eng / eng.mean() * (target_total / n)
    n_ord = rng.poisson(lam).clip(0, 85)

    cust_i, day_i = [], []
    for i in range(n):
        k = int(n_ord[i])
        if k == 0: continue
        s = int(signup_idx[i]); e = int(min(C.N_DAYS_FULL - 1, s + lifespan[i]))
        if e <= s: continue
        span = np.arange(s, e + 1)
        tau = max(lifespan[i] / globals().get("_TAU_DIV", 3.1), 18.0)
        w = DAY_FACTOR[s:e+1] * np.exp(-(span - s) / tau)
        w = w / w.sum()
        cust_i.extend([i]*k); day_i.extend(rng.choice(span, size=k, p=w).tolist())

    cust_i = np.array(cust_i); day_i = np.array(day_i)

    # ---- restaurant
    rid_list = [r["restaurant_id"] for r in C.RESTAURANTS]
    rest = np.empty(len(day_i), dtype=object)
    d_open = (C.REST_D_OPENING - C.START_DATE).days
    for z in C.ZONES:
        m = zones[cust_i] == z
        if not m.any(): continue
        p = np.array([ZONE_AFF[z][r] for r in rid_list])
        idx = np.where(m)[0]
        pre, post = idx[day_i[idx] < d_open], idx[day_i[idx] >= d_open]
        if len(pre):
            q = p.copy(); q[rid_list.index("R_D")] = 0; q = q/q.sum()
            rest[pre] = rng.choice(rid_list, len(pre), p=q)
        if len(post):
            rest[post] = rng.choice(rid_list, len(post), p=p)
            ramp = np.clip((day_i[post]-d_open)/60.0, .18, 1.0)
            drop = (rest[post] == "R_D") & (rng.random(len(post)) > ramp)
            if drop.any():
                q = p.copy(); q[rid_list.index("R_D")] = 0; q = q/q.sum()
                rest[post[drop]] = rng.choice(rid_list, int(drop.sum()), p=q)

    # ---- hour
    hours = np.empty(len(day_i), int)
    for rid in rid_list:
        m = rest == rid
        if not m.any(): continue
        hb = C.HOURLY_BASE[rid]; hrs = np.array(sorted(hb)); wb = np.array([hb[h] for h in hrs], float)
        rh = np.array(sorted(C.HOURLY_RAMADAN)); wr = np.array([C.HOURLY_RAMADAN[h] for h in rh], float)
        if rid == "R_C": wr = wr.copy(); wr[rh >= 24] *= .15
        nb, nr = wb/wb.sum(), wr/wr.sum()
        for gi in np.where(m)[0]:
            d = DAYS[day_i[gi]]
            if is_ramadan(d):
                hours[gi] = rng.choice(rh, p=nr)
            else:
                w = nb
                if d.weekday() == 4:
                    w = nb.copy()
                    w[(hrs >= 12) & (hrs <= 13)] *= .42
                    w[(hrs >= 19) & (hrs <= 23)] *= 1.18
                    w = w/w.sum()
                hours[gi] = rng.choice(hrs, p=w)

    # ---- channel
    chan = np.empty(len(day_i), dtype=object)
    for r in C.RESTAURANTS:
        rid = r["restaurant_id"]; m = rest == rid
        if not m.any(): continue
        di, pu, dl = r["channel_mix"]
        for gi in np.where(m)[0]:
            if dl >= .999: chan[gi] = "delivery"; continue
            d = DAYS[day_i[gi]]; h = hours[gi]
            wd, wp, wl = di, pu, dl
            dist = ZONE_DIST[zones[cust_i[gi]]][rid]
            wl *= math.exp(-max(0.0, dist - 7.0)/3.5)
            if dist > 10: wd *= 1.4; wp *= 1.15
            if d.month in C.SUMMER_MONTHS: wl *= 1.30; wd *= .78
            if h >= 23: wl *= 1.9; wd *= .35
            if is_ramadan(d) and h < 18: wd *= .20
            if d.weekday() in (4, 5): wd *= 1.15
            t = wd + wp + wl
            chan[gi] = rng.choice(["dine_in","pickup","delivery"], p=[wd/t, wp/t, wl/t])

    # ---- assemble
    load = {}
    for i in range(len(day_i)):
        k = (rest[i], day_i[i], hours[i]); load[k] = load.get(k, 0) + 1
    cap = {r["restaurant_id"]: r["kitchen_capacity"] for r in C.RESTAURANTS}
    bprep = {r["restaurant_id"]: r["base_prep"] for r in C.RESTAURANTS}

    orders, items = [], []
    oi_n = 0
    for i in range(len(day_i)):
        di_ = int(day_i[i]); d = DAYS[di_]; rid = rest[i]; ch = chan[i]
        ci = int(cust_i[i]); h = int(hours[i])
        placed = datetime(d.year, d.month, d.day) + timedelta(
            hours=h, minutes=int(rng.integers(0, 45 if (is_ramadan(d) and h == 18) else 60)))

        party = None
        if ch == "dine_in":
            party = int(rng.choice([1,2,3,4,5,6,8], p=[.06,.34,.19,.22,.09,.07,.03]))
            if is_eid(d): party = min(12, party + int(rng.integers(0, 4)))

        picks = pick_basket(rid, E, h, ch, party or 1, float(bpref[ci]))
        Em = E[rid]
        qty = [1 if rng.random() < .87 else int(rng.integers(2, 4)) for _ in picks]
        subtotal = float(sum(Em["price"][p]*q for p, q in zip(picks, qty)))
        max_prep = float(max(Em["prep"][p] for p in picks))

        lo = load[(rid, di_, h)] / cap[rid]
        lm = 1 + .22*lo if lo <= 1 else 1.22 + .95*(lo-1)**1.55
        kitchen = (bprep[rid]*.35 + max_prep*.45 + 1.4*(len(picks)-1)) * lm * rng.lognormal(0, .19)
        if is_ramadan(d) and h == 18: kitchen *= 1.45
        kitchen = float(np.clip(kitchen, 5, 120))
        confirm = float(np.clip(rng.gamma(2.0, .9), .3, 12))

        zone_dl, dist, rider, fee = None, None, None, 0.0
        if ch == "delivery":
            zone_dl = zones[ci] if rng.random() < .88 else str(rng.choice(NEAR_ZONES[rid]))
            dist = float(round(max(.5, ZONE_DIST[zone_dl][rid]*1.30*rng.lognormal(0,.11)
                                   + rng.uniform(.4, 1.3)), 2))
            sp = 26.0
            if h in (13,14,19,20,21): sp *= .74
            if d.weekday() in (4,5): sp *= .90
            if is_ramadan(d) and h == 18: sp *= .55
            rider = dist/sp*60*rng.lognormal(0,.19) + rng.gamma(2.6, 2.6)
            if rng.random() < .15: rider += rng.gamma(2.0, 3.4)
            if rid == "R_B" and C.B_CRISIS[0] <= d <= C.B_CRISIS[1]:
                rider = rider*rng.uniform(1.7, 2.9) + rng.gamma(2.0, 6.0)
            rider = float(np.clip(rider, 4, 180))
            fee = 0.0 if subtotal > 120 else float(round(np.clip(4 + dist*.85, 4, 20), 1))

        promo, disc = None, 0.0
        p_promo = .30 if is_ramadan(d) else .17
        if d.weekday() in (4,5): p_promo += .04
        if rng.random() < p_promo:
            promo = str(rng.choice(C.PROMO_CODES, p=[.18,.20,.16,.10,.18,.18]))
            if promo == "RAMADAN30" and not is_ramadan(d): promo = "FLAT20"
            pct = {"WELCOME25":.25,"FLAT20":.20,"WEEKEND15":.15,
                   "RAMADAN30":.30,"LOYAL10":.10,"APPONLY15":.15}[promo]
            disc = round(min(subtotal*pct, 55), 2)

        crisis = (rid == "R_B" and C.B_CRISIS[0] <= d <= C.B_CRISIS[1])
        u = rng.random()
        pc, pr = .022 + (.05 if crisis else 0), .013 + (.055 if crisis else 0)
        status = "cancelled" if u < pc else "refunded" if u < pc+pr else "completed"

        late = 0.0
        if ch == "delivery":
            late = max(0.0, (confirm + kitchen + rider) - (25 + dist*1.9))
        wait_pen = max(0.0, kitchen - (bprep[rid] + 6))/7.0
        fs = 4.02 - .55*wait_pen + rng.normal(0, 1.08) + (.20 if rid == "R_B" else 0)
        ds = 4.40 - late/6.5 + rng.normal(0, .80) if ch == "delivery" else None
        if status != "completed":
            fs -= 1.6
            if ds is not None: ds -= 1.9
        clamp = lambda x: int(np.clip(round(x), 1, 5))
        f_r = clamp(fs); d_r = clamp(ds) if ds is not None else None
        vals = [v for v in (f_r, d_r) if v is not None]
        p_rate = .11 + (.50 if min(vals) <= 2 else 0) + (.18 if max(vals) >= 5 else 0)
        if rng.random() >= min(p_rate, .9): f_r = d_r = None

        oid = f"O{i+1:06d}"
        prep_done = placed + timedelta(minutes=confirm+kitchen)
        delivered = (prep_done + timedelta(minutes=rider)
                     if (ch == "delivery" and status != "cancelled") else None)

        orders.append(dict(
            order_id=oid, customer_id=cust_ids[ci], restaurant_id=rid, order_channel=ch,
            placed_at=placed, prep_completed_at=prep_done if status != "cancelled" else None,
            delivered_at=delivered, item_count=int(sum(qty)),
            subtotal_aed=round(subtotal, 2), promo_code=promo, discount_aed=disc,
            delivery_fee_aed=fee, order_total_aed=round(subtotal-disc+fee, 2),
            payment_method=str(rng.choice(C.PAYMENTS, p=C.PAY_WEIGHTS)),
            delivery_zone=zone_dl, distance_km=dist, party_size=party,
            order_status=status, rating_food=f_r, rating_delivery=d_r,
            is_ramadan=int(is_ramadan(d)), _day=di_,
        ))
        for p, q in zip(picks, qty):
            oi_n += 1
            items.append(dict(order_item_id=f"OI{oi_n:07d}", order_id=oid,
                              item_id=Em["ids"][p], quantity=q,
                              line_amount_aed=round(float(Em["price"][p])*q, 2)))

    return pd.DataFrame(orders), pd.DataFrame(items)


# ---------------------------------------------------------------- meal plans
def build_subscriptions(customers, meta, orders_all):
    n = C.N_SUBSCRIPTIONS
    eng = meta["engagement"]; loy = meta["loyalty"]
    w = (eng ** .7) + .25; w = w / w.sum()
    pick = rng.choice(len(customers), n, replace=False, p=w)

    rid_list = [r["restaurant_id"] for r in C.RESTAURANTS]
    variant = {r["restaurant_id"]: r["menu_variant"] for r in C.RESTAURANTS}
    rows = []
    for k, ci in enumerate(pick, 1):
        z = customers.home_zone.values[ci]
        p = np.array([ZONE_AFF[z][r] for r in rid_list]) * np.array([1.0, .75, 1.15, 1.45])
        p = p / p.sum()
        rid = str(rng.choice(rid_list, p=p))
        start_off = int(rng.uniform(0, VISIBLE_DAYS - 40))
        start = C.START_DATE + timedelta(days=start_off)
        start -= timedelta(days=start.weekday())
        if rid == "R_D" and start < C.REST_D_OPENING:
            rid = str(rng.choice(["R_A","R_B","R_C"], p=p[:3]/p[:3].sum()))

        plan = str(rng.choice(list(C.PLAN_TYPES), p=[.34, .44, .22]))
        mpw, ppm = C.PLAN_TYPES[plan]

        # weeks retained: rotating menus + loyal customers stay longer
        rot = 1.0 if variant[rid] == "rotating" else 0.0
        mu = 2.35 + .42*loy[ci] + .30*rot + (.18 if plan == "Pro" else 0)
        weeks = int(np.clip(rng.lognormal(mu, .62), 2, 52))
        end = start + timedelta(weeks=weeks)
        if end > C.END_DATE:
            status, end_out = "active", None
        else:
            status, end_out = "cancelled", end
        weeks_live = weeks if status == "cancelled" else max(
            1, int((C.END_DATE - start).days // 7))
        revenue = round(weeks_live * mpw * ppm, 2)
        reason = None
        if status == "cancelled":
            base = (["Too expensive", "Menu repetitive", "Moving / travelling",
                     "Delivery issues", "Portion size", "Found alternative", "No reason given"])
            wts = ([.24, .10, .16, .14, .08, .18, .10] if variant[rid] == "rotating"
                   else [.20, .26, .13, .12, .07, .14, .08])
            reason = str(rng.choice(base, p=wts))
        rows.append(dict(
            sub_id=f"S{k:04d}", customer_id=customers.customer_id.values[ci],
            restaurant_id=rid, plan_type=plan, meals_per_week=mpw,
            price_per_week_aed=round(mpw*ppm, 2), start_date=start, end_date=end_out,
            status=status, menu_variant=variant[rid],
            weeks_active=weeks_live, revenue_aed=revenue, cancellation_reason=reason,
        ))
    return pd.DataFrame(rows)



def build_zones():
    rows = []
    for z, (lat, lon, w, aff) in C.ZONES.items():
        rows.append(dict(zone=z, latitude=lat, longitude=lon,
                         population_weight=round(w, 4),
                         affluence_index=round(aff, 2)))
    return pd.DataFrame(rows)

# ---------------------------------------------------------------- churn label
def label_churn(customers, orders_all):
    """
    churned = placed NO order in the 4 months after the exported window.
    Only customers with >=2 orders inside the window are labelled; the rest
    are marked -1 and should be excluded from modelling (documented).
    """
    cut = VISIBLE_DAYS
    vis = orders_all[(orders_all._day < cut) & (orders_all.order_status == "completed")]
    fut = orders_all[(orders_all._day >= cut) & (orders_all.order_status == "completed")]
    n_vis = vis.groupby("customer_id").size()
    active_future = set(fut.customer_id.unique())

    last_day = vis.groupby("customer_id")._day.max()
    lab = []
    for cid in customers.customer_id:
        k = int(n_vis.get(cid, 0))
        recent = (cut - int(last_day.get(cid, -999))) <= 120
        if k < 2 or not recent:
            lab.append(-1)                       # not "at risk" -> excluded
        else:
            lab.append(0 if cid in active_future else 1)
    out = customers.copy()
    out["churned"] = lab
    return out


# ---------------------------------------------------------------- dirt
def inject_dirt(orders):
    o = orders.copy()
    m = o.promo_code.notna()
    idx = o[m].sample(frac=.34, random_state=7).index
    o.loc[idx, "promo_code"] = [c.lower() if i % 2 == 0 else c.capitalize()
                                for i, c in enumerate(o.loc[idx, "promo_code"])]
    idx2 = o[m].sample(frac=.05, random_state=8).index
    o.loc[idx2, "promo_code"] = " " + o.loc[idx2, "promo_code"].astype(str)

    dm = o.order_channel == "delivery"
    o.loc[o[dm].sample(frac=.02, random_state=9).index, "delivery_zone"] = np.nan

    g = o[dm].sample(frac=.008, random_state=10).index
    half = g[:len(g)//2]
    o.loc[half, "distance_km"] = 0.0
    o.loc[g[len(g)//2:], "distance_km"] = np.round(rng.uniform(180, 400, len(g)-len(half)), 2)

    t = o[dm & o.delivered_at.notna()].sample(n=25, random_state=11).index
    o.loc[t, "delivered_at"] = o.loc[t, "placed_at"] - pd.to_timedelta(
        rng.integers(5, 90, len(t)), unit="m")

    neg = o[o.discount_aed > 0].sample(n=20, random_state=12).index
    o.loc[neg, "discount_aed"] = -o.loc[neg, "discount_aed"]

    pay = o.sample(frac=.03, random_state=13).index
    o.loc[pay, "payment_method"] = o.loc[pay, "payment_method"].replace(
        {"Card": "CARD", "Cash": "cash", "Apple Pay": "ApplePay"})

    o = pd.concat([o, o.sample(n=60, random_state=14)], ignore_index=True)

    cater = o.sample(n=15, random_state=15).index
    o.loc[cater, "item_count"] = rng.integers(35, 90, len(cater))
    o.loc[cater, "subtotal_aed"] = np.round(rng.uniform(1500, 4200, len(cater)), 2)
    o.loc[cater, "order_total_aed"] = (o.loc[cater, "subtotal_aed"]
                                       - o.loc[cater, "discount_aed"]
                                       + o.loc[cater, "delivery_fee_aed"])
    return o


# ---------------------------------------------------------------- main
def main(out):
    os.makedirs(out, exist_ok=True)
    print("Generating LEAN 12-month dataset...")
    rest = build_restaurants()
    menu, tags, pop = build_menu()
    customers, meta = build_customers()
    E = build_basket_engine(menu, tags, pop)
    orders_all, items_all = build_orders(customers, meta, menu, E)
    print(f"  simulated {len(orders_all):,} orders over {C.N_DAYS_FULL} days")

    customers = label_churn(customers, orders_all)

    # export only the visible 12 months
    orders = orders_all[(orders_all._day < VISIBLE_DAYS) &
                        (orders_all.placed_at.dt.date <= C.END_DATE)
                        ].drop(columns=["_day"]).copy()
    items = items_all[items_all.order_id.isin(orders.order_id)].copy()
    subs = build_subscriptions(customers, meta, orders_all)

    orders = inject_dirt(orders)

    lab = customers.churned
    print(f"  customers labelled: {(lab >= 0).sum():,} "
          f"(churn {lab[lab >= 0].mean():.1%}); {(lab < 0).sum():,} excluded (<2 orders)")

    files = {"restaurants.csv": rest, "menu_items.csv": menu, "customers.csv": customers,
             "orders.csv": orders, "order_items.csv": items,
             "meal_plan_subscriptions.csv": subs,
             "zones.csv": build_zones()}
    total = 0
    for name, df in files.items():
        df.to_csv(f"{out}/{name}", index=False)
        total += len(df)
        print(f"  {name:32s} {len(df):>7,} rows  {df.shape[1]:>2} cols")
    print(f"  {'TOTAL':32s} {total:>7,} rows")
    return files


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--out", default="../data2")
    main(ap.parse_args().out)
