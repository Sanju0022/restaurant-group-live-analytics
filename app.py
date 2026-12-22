"""
Saffron Group — Restaurant Analytics
Descriptive · Diagnostic · Predictive · Prescriptive

Run:  streamlit run app.py
"""
import os
import numpy as np
import pandas as pd
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from sqlalchemy import text

from streaming.db import get_engine
from theme import (INK, NAVY, STEEL, SKY, GOLD, TEAL, CORAL, AMBER, SLATE, MIST,
                   PAPER, SURFACE, CAT, REST_COLOR, CHANNEL_COLOR, RISK_COLOR,
                   SEG_COLOR, SEQ_BLUE, rgba, aed)

# ============================================================================
# DESIGN SYSTEM — colors live in theme.py (shared with app_live.py)
# ============================================================================

st.set_page_config(page_title="Saffron Group — Restaurant Analytics",
                   page_icon="◧", layout="wide", initial_sidebar_state="expanded")

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:wght@600;700&family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@500;600&display=swap');
html, body, .stApp {{ background:{PAPER}; }}
.stApp, p, li, label, div, span {{ font-family:'Inter',system-ui,sans-serif; color:{INK}; }}
h1,h2,h3,h4 {{ font-family:'Source Serif 4',Georgia,serif !important; color:{INK} !important;
               letter-spacing:-.01em; }}

.page-eyebrow {{ font-size:.70rem; font-weight:700; letter-spacing:.18em; text-transform:uppercase;
    color:{GOLD}; margin-bottom:.25rem; }}
.page-title {{ font-family:'Source Serif 4',Georgia,serif; font-size:1.95rem; font-weight:700;
    line-height:1.15; margin:0 0 .45rem 0; }}
.page-intro {{ font-size:.95rem; color:{SLATE}; max-width:78ch; line-height:1.55;
    margin-bottom:1.1rem; }}

.stage {{ display:flex; gap:.35rem; margin:.1rem 0 1.5rem 0; }}
.stage-i {{ flex:1; padding:.45rem .6rem; border-radius:5px; background:{SURFACE};
    border:1px solid {MIST}; font-size:.72rem; font-weight:600; color:{SLATE}; text-align:center; }}
.stage-i.on {{ background:{INK}; color:#fff; border-color:{INK}; }}
.stage-i.done {{ background:#E4EBF3; color:{INK}; }}

.kpi {{ background:{SURFACE}; border:1px solid {MIST}; border-radius:8px; padding:.85rem 1rem;
    height:100%; }}
.kpi-l {{ font-size:.68rem; font-weight:700; letter-spacing:.10em; text-transform:uppercase;
    color:{SLATE}; margin-bottom:.3rem; }}
.kpi-v {{ font-family:'IBM Plex Mono',monospace; font-size:1.5rem; font-weight:600;
    line-height:1.15; white-space:nowrap; }}
.kpi-s {{ font-size:.74rem; color:{SLATE}; margin-top:.25rem; }}
.up {{ color:{TEAL}; font-weight:600; }} .down {{ color:{CORAL}; font-weight:600; }}

.sec {{ font-family:'Source Serif 4',Georgia,serif; font-size:1.18rem; font-weight:700;
    margin:1.6rem 0 .1rem 0; padding-bottom:.35rem; border-bottom:2px solid {MIST}; }}
.cap {{ font-size:.80rem; color:{SLATE}; margin:-.2rem 0 1rem 0; line-height:1.5; }}
.note {{ background:#EDF2F8; border-left:3px solid {STEEL}; border-radius:4px;
    padding:.55rem .8rem; font-size:.82rem; color:{SLATE}; margin:.3rem 0 .9rem 0; }}

.ins {{ background:{SURFACE}; border:1px solid {MIST}; border-left:4px solid {GOLD};
    border-radius:6px; padding:1rem 1.2rem; margin-top:.7rem; }}
.act {{ background:#EAF4F2; border:1px solid #BFDCD6; border-left:4px solid {TEAL};
    border-radius:6px; padding:1rem 1.2rem; margin-top:.7rem; }}
.ins-t {{ font-family:'Source Serif 4',Georgia,serif; font-size:1.05rem; font-weight:700;
    margin-bottom:.55rem; }}
.ins-i {{ font-size:.90rem; line-height:1.6; margin-bottom:.42rem; padding-left:1rem;
    position:relative; }}
.ins-i:before {{ content:"▪"; position:absolute; left:0; color:{GOLD}; }}
.act .ins-i:before {{ color:{TEAL}; }}

section[data-testid="stSidebar"] {{ background:{SURFACE}; border-right:1px solid {MIST}; }}
.stTabs [data-baseweb="tab"] {{ font-weight:600; font-size:.88rem; }}
#MainMenu, footer {{ visibility:hidden; }}
</style>
""", unsafe_allow_html=True)


def theme(fig, height=380, legend="bottom", ytitle=None, xtitle=None):
    """Consistent styling with generous margins so titles never collide."""
    top = 62
    bottom = 78 if legend == "bottom" else 48
    fig.update_layout(
        template="plotly_white", height=height,
        font=dict(family="Inter, sans-serif", size=12, color=INK),
        title=dict(font=dict(family="Source Serif 4, Georgia, serif", size=15, color=INK),
                   x=0, xanchor="left", y=0.97, yanchor="top"),
        paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
        margin=dict(l=12, r=16, t=top, b=bottom),
        hoverlabel=dict(bgcolor=INK, font=dict(color="white", family="Inter", size=12)),
    )
    if legend == "bottom":
        fig.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.16,
                                      xanchor="left", x=0, title=None,
                                      font=dict(size=11)))
    elif legend == "none":
        fig.update_layout(showlegend=False)
    fig.update_xaxes(gridcolor=MIST, zerolinecolor=MIST, linecolor=MIST,
                     title_font=dict(size=11.5, color=SLATE), tickfont=dict(size=11))
    fig.update_yaxes(gridcolor=MIST, zerolinecolor=MIST, linecolor=MIST,
                     title_font=dict(size=11.5, color=SLATE), tickfont=dict(size=11))
    if ytitle: fig.update_yaxes(title_text=ytitle)
    if xtitle: fig.update_xaxes(title_text=xtitle)
    return fig


# ---------- UI helpers ----------
STAGES = ["Descriptive", "Diagnostic", "Predictive", "Prescriptive"]


def page_head(eyebrow, title, intro, stage=None):
    html = (f'<div class="page-eyebrow">{eyebrow}</div>'
            f'<div class="page-title">{title}</div>'
            f'<div class="page-intro">{intro}</div>')
    if stage is not None:
        html += '<div class="stage">'
        for i, s in enumerate(STAGES):
            cls = "on" if i == stage else ("done" if i < stage else "")
            html += f'<div class="stage-i {cls}">{i+1}. {s}</div>'
        html += "</div>"
    st.markdown(html, unsafe_allow_html=True)


def section(t):
    st.markdown(f'<div class="sec">{t}</div>', unsafe_allow_html=True)


def kpi(label, value, sub="", delta=None):
    d = ""
    if delta is not None:
        cls = "up" if delta >= 0 else "down"
        d = f'<span class="{cls}">{"▲" if delta>=0 else "▼"} {abs(delta):.1f}%</span> '
    st.markdown(f'<div class="kpi"><div class="kpi-l">{label}</div>'
                f'<div class="kpi-v">{value}</div><div class="kpi-s">{d}{sub}</div></div>',
                unsafe_allow_html=True)


def cap(t): st.markdown(f'<div class="cap">{t}</div>', unsafe_allow_html=True)
def note(t): st.markdown(f'<div class="note">{t}</div>', unsafe_allow_html=True)


def insights(title, items, kind="ins"):
    h = f'<div class="{kind}"><div class="ins-t">{title}</div>'
    for i in items:
        h += f'<div class="ins-i">{i}</div>'
    st.markdown(h + "</div>", unsafe_allow_html=True)


def spark(series, color=INK, h=48):
    f = go.Figure(go.Scatter(y=list(series), mode="lines",
                             line=dict(color=color, width=1.8),
                             fill="tozeroy", fillcolor=rgba(color, .13), hoverinfo="skip"))
    f.update_layout(height=h, margin=dict(l=0, r=0, t=2, b=0),
                    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                    xaxis=dict(visible=False), yaxis=dict(visible=False), showlegend=False)
    return f


# ============================================================================
# DATA — reads from the Postgres container (docker-compose.yml), the same
# database streaming/producer.py writes live orders into. History rows
# (source='history', from streaming/seed_from_csv.py) and live rows
# (source='live') are just rows in the same tables; no distinction is made
# here, so this view grows as the streamer runs.
# ============================================================================
@st.cache_resource
def db_engine():
    return get_engine()


def db_reachable():
    try:
        with db_engine().begin() as cx:
            cx.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


@st.cache_data(show_spinner="Loading data…", ttl=15)
def load_data():
    engine = db_engine()
    o = pd.read_sql(text("SELECT * FROM orders"), engine,
                    parse_dates=["placed_at", "prep_completed_at", "delivered_at"])
    c = pd.read_sql(text("SELECT * FROM customers"), engine, parse_dates=["signup_date"])
    oi = pd.read_sql(text("SELECT * FROM order_items"), engine)
    m = pd.read_sql(text("SELECT * FROM menu_items"), engine)
    s = pd.read_sql(text("SELECT * FROM meal_plan_subscriptions"), engine,
                    parse_dates=["start_date", "end_date"])
    r = pd.read_sql(text("SELECT * FROM restaurants"), engine, parse_dates=["opened_date"])
    z = pd.read_sql(text("SELECT * FROM zones"), engine)

    raw_rows = dict(orders=len(o), order_items=len(oi), customers=len(c),
                    meal_plans=len(s), menu_items=len(m), restaurants=len(r), zones=len(z))
    missing_before = (o.isna().mean() * 100).round(1)

    # ---- cleaning ----
    dup = len(o) - len(o.drop_duplicates(subset="order_id"))
    o = o.drop_duplicates().drop_duplicates(subset="order_id", keep="first")
    promo_before = o.promo_code.dropna().nunique()
    o["promo_code"] = (o.promo_code.astype("string").str.strip().str.upper()
                       .replace({"": pd.NA, "NAN": pd.NA}))
    bad_time = int((o.delivered_at < o.placed_at).sum())
    o.loc[o.delivered_at < o.placed_at, "delivered_at"] = pd.NaT
    neg = int((o.discount_aed < 0).sum())
    o["discount_aed"] = o.discount_aed.abs()
    baddist = int(((o.distance_km <= 0) | (o.distance_km > 40)).sum())
    o.loc[(o.distance_km <= 0) | (o.distance_km > 40), "distance_km"] = np.nan
    o["distance_km"] = o.distance_km.fillna(
        o.groupby("restaurant_id").distance_km.transform("median"))
    hz = c.set_index("customer_id").home_zone
    mz = o.delivery_zone.isna() & (o.order_channel == "delivery")
    nzone = int(mz.sum())
    o.loc[mz, "delivery_zone"] = o.loc[mz, "customer_id"].map(hz)
    o["was_rated"] = o.rating_food.notna().astype(int)

    # ---- derived ----
    o["kitchen_min"] = (o.prep_completed_at - o.placed_at).dt.total_seconds() / 60
    o["rider_min"] = (o.delivered_at - o.prep_completed_at).dt.total_seconds() / 60
    o["total_min"] = (o.delivered_at - o.placed_at).dt.total_seconds() / 60
    o["promised_min"] = 25 + 1.9 * o.distance_km
    o["lateness"] = (o.total_min - o.promised_min).clip(lower=0)
    o["is_late"] = np.where(o.total_min.isna(), np.nan, (o.lateness > 10).astype(float))
    o["hour"] = o.placed_at.dt.hour
    o["dow"] = o.placed_at.dt.dayofweek
    o["dow_name"] = o.placed_at.dt.day_name()
    o["date"] = o.placed_at.dt.date
    o["month"] = o.placed_at.dt.to_period("M").dt.to_timestamp()
    o["is_weekend"] = o.dow.isin([5, 6]).astype(int)
    o["daypart"] = pd.cut(o.hour, [-1, 11, 15, 18, 22, 24],
                          labels=["Morning", "Lunch", "Afternoon", "Dinner", "Late night"])
    o["used_promo"] = (o.discount_aed > 0).astype(int)
    o["channel_label"] = o.order_channel.map({"dine_in": "Dine In", "pickup": "Pickup",
                                              "delivery": "Delivery"})
    o = o.merge(r[["restaurant_id", "restaurant_name", "zone", "price_tier"]],
                on="restaurant_id", how="left")

    oi = oi[oi.order_id.isin(o.order_id)].merge(m, on="item_id", how="left")
    oi["line_cost"] = oi.item_cost_aed * oi.quantity
    oi["line_margin"] = oi.line_amount_aed - oi.line_cost

    quality = dict(duplicates=dup, promo_variants=promo_before, bad_timestamps=bad_time,
                   negative_discounts=neg, bad_distance=baddist, missing_zone=nzone,
                   raw_rows=raw_rows, missing_before=missing_before)
    return o, c, oi, m, s, r, z, quality


@st.cache_data(show_spinner="Building customer profiles…")
def build_features(_o, _c, _oi, _s):
    comp = _o[(_o.order_status == "completed") & _o.customer_id.notna()].copy()
    SNAP = comp.placed_at.max()
    om = _oi.groupby("order_id").agg(cost=("line_cost", "sum"),
                                     gross=("line_amount_aed", "sum")).reset_index()
    comp = comp.merge(om, on="order_id", how="left")
    comp["margin_aed"] = comp.gross - comp.cost - comp.discount_aed

    f = comp.groupby("customer_id").agg(
        recency=("placed_at", lambda x: (SNAP - x.max()).days),
        frequency=("order_id", "size"),
        monetary=("order_total_aed", "sum"),
        avg_order_value=("order_total_aed", "mean"),
        total_margin=("margin_aed", "sum"),
        avg_items=("item_count", "mean"),
        tenure_days=("placed_at", lambda x: (SNAP - x.min()).days),
        pct_delivery=("order_channel", lambda x: (x == "delivery").mean()),
        pct_weekend=("is_weekend", "mean"),
        pct_promo=("used_promo", "mean"),
        late_rate=("is_late", "mean"),
        avg_rating=("rating_food", "mean"),
        n_restaurants=("restaurant_id", "nunique"),
        first_order=("placed_at", "min"), last_order=("placed_at", "max"))
    for d in (30, 60, 90, 180):
        f[f"orders_{d}d"] = (comp[comp.placed_at > SNAP - pd.Timedelta(days=d)]
                             .groupby("customer_id").size().reindex(f.index).fillna(0))
    f["avg_interval_days"] = f.tenure_days / f.frequency.clip(lower=1)
    f["recency_vs_interval"] = f.recency / f.avg_interval_days.replace(0, np.nan)
    f["trend_30_90"] = f.orders_30d / (f.orders_90d / 3).replace(0, np.nan)
    f["trend_90_180"] = f.orders_90d / (f.orders_180d / 2).replace(0, np.nan)
    f["margin_per_order"] = f.total_margin / f.frequency
    cu = (_oi.merge(comp[["order_id", "customer_id"]], on="order_id")
          .groupby(["customer_id", "cuisine"]).size().rename("n").reset_index())
    f["cuisine_variety"] = cu.groupby("customer_id").apply(
        lambda g: float(-((g.n / g.n.sum()) * np.log2(g.n / g.n.sum())).sum()))
    f["has_meal_plan"] = f.index.isin(_s.customer_id).astype(int)
    f = f.join(_c.set_index("customer_id")[
        ["home_zone", "age_band", "acquisition_channel", "referred_by_flag",
         "preferred_platform", "churned", "signup_date"]])
    return f.reset_index(), SNAP


@st.cache_resource(show_spinner="Training models…")
def train_models(_feat, key, tuned):
    from sklearn.model_selection import train_test_split, GridSearchCV, StratifiedKFold
    from sklearn.pipeline import Pipeline
    from sklearn.compose import ColumnTransformer
    from sklearn.preprocessing import OneHotEncoder, StandardScaler
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.neighbors import KNeighborsClassifier
    from sklearn.tree import DecisionTreeClassifier
    from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
    from sklearn.cluster import KMeans
    from sklearn.decomposition import PCA
    from sklearn.metrics import (roc_auc_score, roc_curve, accuracy_score, precision_score,
                                 recall_score, f1_score, confusion_matrix)

    feat = _feat.copy()
    lab = feat[feat.churned >= 0].copy()
    DROP = ["customer_id", "churned", "signup_date", "first_order", "last_order"]
    X = lab.drop(columns=[c for c in DROP if c in lab.columns])
    X = X.replace([np.inf, -np.inf], np.nan)
    y = lab.churned.astype(int).values

    cat = X.select_dtypes(include=["object"]).columns.tolist()
    num = [c for c in X.columns if c not in cat]
    pre = ColumnTransformer([
        ("num", SimpleImputer(strategy="median"), num),
        ("cat", Pipeline([("i", SimpleImputer(strategy="most_frequent")),
                          ("o", OneHotEncoder(handle_unknown="ignore", drop="first",
                                              sparse_output=False))]), cat)])
    Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=.2, stratify=y, random_state=42)

    ALGOS = {
        "Logistic Regression": (LogisticRegression(max_iter=3000, C=.6, random_state=42), True,
                                {"clf__C": [0.1, 0.6, 2.0]}),
        "K-Nearest Neighbours": (KNeighborsClassifier(n_neighbors=35, weights="distance"), True,
                                 {"clf__n_neighbors": [15, 35, 55]}),
        "Decision Tree": (DecisionTreeClassifier(max_depth=5, min_samples_leaf=30,
                                                 random_state=42), False,
                          {"clf__max_depth": [3, 5, 8], "clf__min_samples_leaf": [20, 40]}),
        "Random Forest": (RandomForestClassifier(n_estimators=300, min_samples_leaf=10,
                                                 random_state=42, n_jobs=-1), False,
                          {"clf__max_depth": [8, None], "clf__min_samples_leaf": [8, 20]}),
        "Gradient Boosting": (GradientBoostingClassifier(n_estimators=200, learning_rate=.05,
                                                         max_depth=3, random_state=42), False,
                              {"clf__learning_rate": [0.05, 0.1], "clf__max_depth": [2, 3]}),
    }
    cv = StratifiedKFold(5, shuffle=True, random_state=42)
    rows, roc_d, fitted, preds, params = [], {}, {}, {}, {}
    for name, (mdl, scale, grid) in ALGOS.items():
        steps = [("pre", pre)] + ([("sc", StandardScaler())] if scale else []) + [("clf", mdl)]
        pipe = Pipeline(steps)
        if tuned:
            gs = GridSearchCV(pipe, grid, cv=cv, scoring="roc_auc", n_jobs=-1)
            gs.fit(Xtr, ytr)
            pipe = gs.best_estimator_
            params[name] = {k.replace("clf__", ""): v for k, v in gs.best_params_.items()}
        else:
            pipe.fit(Xtr, ytr)
            params[name] = {"note": "defaults"}
        fitted[name] = pipe
        pte, ptr = pipe.predict_proba(Xte)[:, 1], pipe.predict_proba(Xtr)[:, 1]
        preds[name] = dict(tr=ptr, te=pte)
        b, a = (pte >= .5).astype(int), (ptr >= .5).astype(int)
        rows.append({"Model": name,
                     "Train accuracy": accuracy_score(ytr, a),
                     "Test accuracy": accuracy_score(yte, b),
                     "Precision": precision_score(yte, b, zero_division=0),
                     "Recall": recall_score(yte, b),
                     "F1": f1_score(yte, b),
                     "AUC": roc_auc_score(yte, pte),
                     "Overfit gap": roc_auc_score(ytr, ptr) - roc_auc_score(yte, pte)})
        fpr, tpr, _ = roc_curve(yte, pte)
        roc_d[name] = (fpr, tpr, roc_auc_score(yte, pte))
    metrics = pd.DataFrame(rows).set_index("Model")
    BEST = metrics.AUC.idxmax()

    names = list(num)
    if cat:
        names += list(pre.fit(X).named_transformers_["cat"].named_steps["o"]
                      .get_feature_names_out(cat))
    clf = fitted[BEST].named_steps["clf"]
    imp = (pd.Series(clf.feature_importances_, index=names) if hasattr(clf, "feature_importances_")
           else pd.Series(np.abs(clf.coef_[0]), index=names)).sort_values(ascending=False)
    lg = Pipeline([("pre", pre), ("sc", StandardScaler()),
                   ("clf", LogisticRegression(max_iter=3000, random_state=42))]).fit(Xtr, ytr)
    coef = pd.Series(lg.named_steps["clf"].coef_[0], index=names).sort_values()

    scored = lab.copy()
    scored["churn_probability"] = fitted[BEST].predict_proba(X)[:, 1]

    # ---- segments ----
    CF = ["recency", "frequency", "monetary", "avg_order_value"]
    seg = feat[feat.frequency >= 2].copy()
    Xs = StandardScaler().fit_transform(np.log1p(seg[CF]))
    ks = list(range(2, 9))
    inertia, sils = [], []
    from sklearn.metrics import silhouette_score
    for k in ks:
        km_ = KMeans(n_clusters=k, n_init=10, random_state=42).fit(Xs)
        inertia.append(km_.inertia_); sils.append(silhouette_score(Xs, km_.labels_))
    km = KMeans(n_clusters=3, n_init=25, random_state=42).fit(Xs)
    seg["cluster"] = km.labels_
    pca = PCA(n_components=3, random_state=42)
    comps = pca.fit_transform(Xs)
    for i in range(3):
        seg[f"PC{i+1}"] = comps[:, i]
    prof = seg.groupby("cluster")[CF].mean()
    score = (prof.recency.rank() + prof.frequency.rank(ascending=False)
             + prof.monetary.rank(ascending=False))
    nm = dict(zip(score.sort_values().index, ["Champions", "Regulars", "Lapsing"]))
    seg["segment"] = seg.cluster.map(nm)

    return dict(metrics=metrics, roc=roc_d, best=BEST, fitted=fitted, preds=preds,
                params=params, ytr=ytr, yte=yte, Xte=Xte, importance=imp, coef=coef,
                scored=scored, segments=seg, elbow=(ks, inertia), sils=sils,
                explained=pca.explained_variance_ratio_, kmeans=km, feature_cols=list(X.columns),
                X_template=X.iloc[[0]].copy(), n_train=len(Xtr), n_test=len(Xte))


# ============================================================================
# LOAD + SIDEBAR
# ============================================================================
if not db_reachable():
    st.error("Can't reach the Postgres database. Start it with `docker compose up -d`, then "
             "run `python streaming/seed_from_csv.py` once to load the historical dataset. "
             "Set the DATABASE_URL environment variable if it isn't running on localhost:5432.")
    st.stop()

orders, customers, oitems, menu, subs, rests, zones, QUAL = load_data()
feat_all, SNAP = build_features(orders, customers, oitems, subs)

PAGES = ["Data Overview", "Descriptive Analysis", "Diagnostic Analysis",
         "Customer Segmentation", "Predictive Analysis", "Prescriptive Analysis",
         "What-If Simulator"]

with st.sidebar:
    st.markdown(f"<h3 style='margin:0'>◧ Saffron Group</h3>"
                f"<div style='color:{SLATE};font-size:.78rem;margin-bottom:.9rem'>"
                f"Restaurant Analytics Platform</div>", unsafe_allow_html=True)
    page = st.radio("Navigation", PAGES, label_visibility="collapsed", key="nav")

    st.markdown("---")
    st.markdown("**Global filters**")
    dmin, dmax = orders.placed_at.min().date(), orders.placed_at.max().date()
    dr = st.date_input("Reporting period", (dmin, dmax), min_value=dmin, max_value=dmax)
    d_from, d_to = dr if isinstance(dr, tuple) and len(dr) == 2 else (dmin, dmax)

    rlab = {r.restaurant_id: f"{r.restaurant_id} · {r.restaurant_name}"
            for r in rests.sort_values("restaurant_id").itertuples()}
    sel_rest = st.multiselect("Restaurant", list(rlab), default=list(rlab),
                              format_func=lambda x: rlab[x])
    sel_chan = st.multiselect("Order channel", ["Dine In", "Pickup", "Delivery"],
                              default=["Dine In", "Pickup", "Delivery"])
    sel_zone = st.multiselect("Customer home area", sorted(customers.home_zone.unique()),
                              default=[], help="Empty selects every area")
    sel_rest = sel_rest or list(rlab)
    sel_chan = sel_chan or ["Dine In", "Pickup", "Delivery"]

    st.markdown("---")
    st.caption(f"{dmin:%d %b %Y} – {dmax:%d %b %Y} · {len(orders):,} orders · "
               f"{len(customers):,} customers")

TUNED = st.session_state.get("train_mode", "80 / 20 split").startswith("Grid")
M = train_models(feat_all, f"{len(feat_all)}-{int(feat_all.monetary.sum())}", TUNED)

mask = (orders.placed_at.dt.date.between(d_from, d_to)
        & orders.restaurant_id.isin(sel_rest)
        & orders.channel_label.isin(sel_chan))
if sel_zone:
    zc = set(customers.loc[customers.home_zone.isin(sel_zone), "customer_id"])
    mask &= orders.customer_id.isin(zc)

O = orders[mask].copy()
OK = O[O.order_status == "completed"]
OI = oitems[oitems.order_id.isin(O.order_id)]
SUB = subs if not sel_rest else subs[subs.restaurant_id.isin(sel_rest)]

if len(OK) == 0:
    st.warning("No orders match the current filters. Widen the reporting period or add a restaurant.")
    st.stop()
if len(O) < len(orders):
    st.markdown(f"<div class='note'>Filters active — <b>{len(O):,}</b> of {len(orders):,} "
                f"orders in view.</div>", unsafe_allow_html=True)


# ============================================================================
# 1. DATA OVERVIEW
# ============================================================================
def page_overview():
    page_head("Reference", "Data Overview",
              "Structure, coverage and quality of the seven tables behind this platform. "
              "Twelve months of trading for a four-outlet Dubai restaurant group.")

    c = st.columns(5)
    with c[0]: kpi("Tables", "7", "relational, joined on IDs")
    with c[1]: kpi("Total records", f"{sum(QUAL['raw_rows'].values()):,}", "across all tables")
    with c[2]: kpi("Reporting period", "12 months",
                   f"{orders.placed_at.min():%b %Y} – {orders.placed_at.max():%b %Y}")
    with c[3]: kpi("Orders", f"{len(orders):,}",
                   f"{len(orders)/orders.date.nunique():.0f} per day")
    with c[4]: kpi("Customers", f"{len(customers):,}", "loyalty programme members")

    section("Table inventory")
    a, b = st.columns([1.05, 1])
    with a:
        inv = pd.DataFrame([
            ["orders", QUAL["raw_rows"]["orders"], "Transaction header — when, where, value, timings"],
            ["order_items", QUAL["raw_rows"]["order_items"], "Line items — the dish-level basket"],
            ["customers", QUAL["raw_rows"]["customers"], "Demographics, acquisition and churn label"],
            ["meal_plan_subscriptions", QUAL["raw_rows"]["meal_plans"], "Weekly subscription contracts"],
            ["menu_items", QUAL["raw_rows"]["menu_items"], "Price and food cost per dish"],
            ["zones", QUAL["raw_rows"]["zones"], "Delivery area coordinates"],
            ["restaurants", QUAL["raw_rows"]["restaurants"], "Outlet location, format and capacity"],
        ], columns=["Table", "Records", "Contents"])
        st.dataframe(inv, hide_index=True, width="stretch", height=290)
    with b:
        iv = inv.sort_values("Records")
        fig = px.bar(iv, x="Records", y="Table", orientation="h", text="Records",
                     color_discrete_sequence=[NAVY], title="Records per table (log scale)")
        fig.update_traces(texttemplate="%{text:,}", textposition="outside", cliponaxis=False)
        fig.update_layout(xaxis_type="log")
        st.plotly_chart(theme(fig, 320, legend="none", xtitle="Records (log scale)", ytitle=""),
                        width="stretch")

    section("Business composition")
    g1, g2, g3 = st.columns(3)
    comp_all = orders[orders.order_status == "completed"]
    with g1:
        rv = (comp_all.groupby("restaurant_name").order_total_aed.sum()
              .sort_values().reset_index())
        rv["rid"] = rv.restaurant_name.map(
            rests.set_index("restaurant_name").restaurant_id)
        fig = px.bar(rv, x="order_total_aed", y="restaurant_name", orientation="h",
                     color="rid", color_discrete_map=REST_COLOR,
                     title="Revenue by restaurant", text="order_total_aed")
        fig.update_traces(texttemplate="AED %{text:,.0f}", textposition="outside", cliponaxis=False)
        st.plotly_chart(theme(fig, 330, legend="none",
                              xtitle="Revenue (AED)", ytitle=""), width="stretch")
    with g2:
        ch = comp_all.channel_label.value_counts().reset_index()
        ch.columns = ["Channel", "Orders"]
        fig = px.pie(ch, names="Channel", values="Orders", hole=.55,
                     color="Channel", color_discrete_map=CHANNEL_COLOR,
                     title="Orders by channel")
        fig.update_traces(textinfo="percent+label", textposition="outside")
        st.plotly_chart(theme(fig, 330, legend="none"), width="stretch")
    with g3:
        ac = customers.acquisition_channel.value_counts().sort_values().reset_index()
        ac.columns = ["Channel", "Customers"]
        fig = px.bar(ac, x="Customers", y="Channel", orientation="h",
                     color_discrete_sequence=[TEAL], title="Customers by acquisition channel")
        st.plotly_chart(theme(fig, 330, legend="none", xtitle="Customers", ytitle=""),
                        width="stretch")

    section("Coverage over time")
    t1, t2 = st.columns([1.5, 1])
    with t1:
        vol = comp_all.groupby(["month", "restaurant_name"]).size().reset_index(name="Orders")
        fig = px.area(vol, x="month", y="Orders", color="restaurant_name",
                      color_discrete_sequence=CAT, title="Monthly order volume by restaurant")
        fig.update_layout(hovermode="x unified")
        st.plotly_chart(theme(fig, 340, xtitle="Month", ytitle="Orders"), width="stretch")
        cap("R_D (cloud kitchen) opens in August 2025, which is why it has no volume before then.")
    with t2:
        cov = pd.DataFrame({
            "Field": ["Food rating", "Delivery rating", "Delivery zone", "Party size",
                      "Promo code", "Delivery timestamp"],
            "Populated %": [
                orders.rating_food.notna().mean() * 100,
                orders.rating_delivery.notna().mean() * 100,
                orders.delivery_zone.notna().mean() * 100,
                orders.party_size.notna().mean() * 100,
                orders.promo_code.notna().mean() * 100,
                orders.delivered_at.notna().mean() * 100]}).sort_values("Populated %")
        fig = px.bar(cov, x="Populated %", y="Field", orientation="h", text="Populated %",
                     color_discrete_sequence=[STEEL], title="Field completeness")
        fig.update_traces(texttemplate="%{text:.0f}%", textposition="outside", cliponaxis=False)
        fig.update_layout(xaxis_range=[0, 118])
        st.plotly_chart(theme(fig, 340, legend="none", xtitle="% of rows populated", ytitle=""),
                        width="stretch")
        cap("Low rating coverage is expected: most customers never leave feedback. Blank ratings "
            "are kept as blanks, never imputed.")

    section("Data quality treatment")
    q = pd.DataFrame([
        ["Duplicate order records", f"{QUAL['duplicates']:,}", "Removed"],
        ["Promo codes with inconsistent case", f"{QUAL['promo_variants']:,}", "Standardised to upper case"],
        ["Delivery timestamp before order time", f"{QUAL['bad_timestamps']:,}", "Timestamp cleared, order kept"],
        ["Negative discount values", f"{QUAL['negative_discounts']:,}", "Converted to absolute value"],
        ["Impossible delivery distances", f"{QUAL['bad_distance']:,}", "Replaced with restaurant median"],
        ["Missing delivery zone", f"{QUAL['missing_zone']:,}", "Filled from customer home area"],
        ["Missing ratings", f"{int(orders.rating_food.isna().sum()):,}", "Left blank — not missing at random"],
    ], columns=["Issue found", "Records affected", "Treatment applied"])
    st.dataframe(q, hide_index=True, width="stretch")

    insights("Summary", [
        f"<b>{sum(QUAL['raw_rows'].values()):,} records across seven linked tables</b>, covering "
        f"{orders.placed_at.min():%B %Y} to {orders.placed_at.max():%B %Y}.",
        "<b>Item-level cost data is available</b>, so profitability can be measured per dish "
        "rather than inferred from revenue alone.",
        "<b>The customer table carries a churn outcome</b> measured after the reporting period "
        "closes, which is what makes the predictive section possible without look-ahead bias.",
        f"<b>{QUAL['duplicates'] + QUAL['bad_timestamps'] + QUAL['negative_discounts']} records "
        "required correction</b>; all treatments are listed above and applied consistently.",
    ])


# ============================================================================
# 2. DESCRIPTIVE
# ============================================================================
def page_descriptive():
    page_head("Stage 1 of 4", "Descriptive Analysis",
              "Trading performance over the reporting period: revenue, demand patterns, menu "
              "composition and the meal-plan subscription business.", stage=0)

    rev = OK.order_total_aed.sum()
    mid = OK.placed_at.min() + (OK.placed_at.max() - OK.placed_at.min()) / 2
    h1 = OK[OK.placed_at <= mid].order_total_aed.sum()
    h2 = OK[OK.placed_at > mid].order_total_aed.sum()
    growth = (h2 / h1 - 1) * 100 if h1 else 0
    sub_rev = SUB.revenue_aed.sum()
    margin = OI.line_margin.sum() - OK.discount_aed.sum()

    c = st.columns(5)
    with c[0]:
        kpi("À-la-carte revenue", aed(rev), "half-on-half", growth)
        st.plotly_chart(spark(OK.groupby("date").order_total_aed.sum().rolling(7).mean().dropna(), NAVY),
                        width="stretch", config={"displayModeBar": False})
    with c[1]:
        kpi("Meal-plan revenue", aed(sub_rev),
            f"{sub_rev/(rev+sub_rev):.0%} of group revenue")
    with c[2]:
        kpi("Orders", f"{len(OK):,}", f"{len(OK)/max(OK.date.nunique(),1):.0f} per day")
        st.plotly_chart(spark(OK.groupby("date").size().rolling(7).mean().dropna(), TEAL),
                        width="stretch", config={"displayModeBar": False})
    with c[3]:
        kpi("Average order value", aed(OK.order_total_aed.mean(), 1), "per completed order")
    with c[4]:
        kpi("Food contribution margin", aed(margin),
            f"{margin/max(rev,1):.0%} of revenue, before labour and rent")

    # ---------- revenue trend ----------
    section("1.1  Revenue performance")
    r1, r2 = st.columns([2.6, 1])
    with r2:
        split = st.selectbox("Series breakdown", ["Total", "By restaurant", "By channel"],
                             key="d_split")
        st.markdown("<div style='height:.4rem'></div>", unsafe_allow_html=True)
        show_ma = st.checkbox("Daily (7-day average)", value=False, key="d_ma")
    with r1:
        keycol = {"Total": None, "By restaurant": "restaurant_name",
                  "By channel": "channel_label"}[split]
        xcol = "date" if show_ma else "month"
        grp = [xcol] + ([keycol] if keycol else [])
        src = OK.groupby(grp).order_total_aed.sum().reset_index()
        cmap = (REST_COLOR if keycol == "restaurant_name" else
                CHANNEL_COLOR if keycol == "channel_label" else None)
        if keycol == "restaurant_name":
            src["k"] = src.restaurant_name.map(rests.set_index("restaurant_name").restaurant_id)
            fig = px.line(src, x=xcol, y="order_total_aed", color="restaurant_name",
                          markers=not show_ma, color_discrete_sequence=CAT,
                          title="Revenue over time")
        else:
            fig = px.line(src, x=xcol, y="order_total_aed", color=keycol,
                          markers=not show_ma,
                          color_discrete_map=cmap, color_discrete_sequence=CAT,
                          title="Revenue over time")
        fig.update_layout(hovermode="x unified", yaxis_tickprefix="AED ")
        for dt_, lbl, col in [("2025-08-01", "R_D opens", TEAL),
                              ("2026-01-12", "Courier incident", CORAL)]:
            ts = pd.Timestamp(dt_)
            if d_from <= ts.date() <= d_to:
                fig.add_vline(x=ts, line_dash="dot", line_color=col, line_width=1.6)
                fig.add_annotation(x=ts, y=1.02, yref="paper", text=lbl, showarrow=False,
                                   font=dict(size=10, color=col), yanchor="bottom")
        st.plotly_chart(theme(fig, 390, xtitle="", ytitle="Revenue (AED)"),
                        width="stretch")
    cap("Two operational events are marked. Revenue builds through the winter season and peaks "
        "around Ramadan and Eid in February–March.")

    # ---------- restaurant comparison ----------
    section("1.2  Outlet performance")
    p = OK.groupby(["restaurant_id", "restaurant_name"]).agg(
        Revenue=("order_total_aed", "sum"), Orders=("order_id", "size"),
        AOV=("order_total_aed", "mean")).reset_index()
    mix = pd.crosstab(OK.restaurant_name, OK.channel_label, normalize="index").reset_index()
    o1, o2 = st.columns([1, 1])
    with o1:
        fig = px.scatter(p, x="Orders", y="AOV", size="Revenue", color="restaurant_id",
                         color_discrete_map=REST_COLOR, size_max=52, text="restaurant_name",
                         title="Order volume against average order value")
        fig.update_traces(textposition="top center", textfont=dict(size=10))
        st.plotly_chart(theme(fig, 360, legend="none", xtitle="Completed orders",
                              ytitle="Average order value (AED)"), width="stretch")
        cap("Bubble area is total revenue. High volume with a low ticket is a different business "
            "from low volume with a high ticket, and they need different targets.")
    with o2:
        mm = mix.melt(id_vars="restaurant_name", var_name="Channel", value_name="Share")
        fig = px.bar(mm, x="Share", y="restaurant_name", color="Channel", orientation="h",
                     color_discrete_map=CHANNEL_COLOR, title="Sales channel mix by outlet")
        fig.update_layout(barmode="stack", xaxis_tickformat=".0%")
        st.plotly_chart(theme(fig, 360, xtitle="Share of orders", ytitle=""),
                        width="stretch")
        cap("R_D is a delivery-only cloud kitchen. R_B is dine-in led; R_C leans on pickup.")

    # ---------- demand ----------
    section("1.3  Demand patterns")
    note("Ramadan does not reduce demand, it relocates it. Daytime trade nearly disappears and "
         "the evening compresses into the hour after sunset — a staffing question, not a sales one.")
    h1c, h2c = st.columns([1.5, 1])
    with h1c:
        period = st.radio("Period", ["All weeks", "Normal weeks", "Ramadan"],
                          horizontal=True, key="ram_sel")
        src = (OK if period == "All weeks"
               else OK[OK.is_ramadan == (1 if period == "Ramadan" else 0)])
        if len(src):
            piv = (src.pivot_table(index="dow", columns="hour", values="order_id",
                                   aggfunc="size").reindex(range(7)).fillna(0))
            piv.index = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
                         "Saturday", "Sunday"]
            fig = px.imshow(piv, color_continuous_scale=SEQ_BLUE, aspect="auto",
                            labels=dict(x="Hour of day", y="", color="Orders"),
                            title=f"Order volume by weekday and hour — {period.lower()}")
            fig.update_layout(coloraxis_colorbar=dict(title="Orders", thickness=12))
            st.plotly_chart(theme(fig, 350, legend="none", xtitle="Hour of day", ytitle=""),
                            width="stretch")
        r_, n_ = OK[OK.is_ramadan == 1], OK[OK.is_ramadan == 0]
        if len(r_) and len(n_):
            cap(f"Midday share (12:00–15:00): {n_.hour.between(12,15).mean():.1%} in normal weeks "
                f"versus {r_.hour.between(12,15).mean():.1%} during Ramadan. The 18:00 iftar hour "
                f"alone carries {(r_.hour==18).mean():.0%} of Ramadan orders. "
                "The UAE weekend is Saturday–Sunday.")
    with h2c:
        dp = (OK.groupby(["daypart", "channel_label"], observed=True).size()
              .reset_index(name="Orders"))
        fig = px.bar(dp, x="daypart", y="Orders", color="channel_label",
                     color_discrete_map=CHANNEL_COLOR, barmode="stack",
                     title="Orders by daypart and channel")
        st.plotly_chart(theme(fig, 350, xtitle="Daypart", ytitle="Orders"),
                        width="stretch")
        cap("Delivery dominates late night; dine-in peaks at dinner. Staffing should follow this "
            "shape rather than a flat rota.")

    # ---------- order value distribution ----------
    section("1.4  Order value distribution")
    v1, v2 = st.columns([1.4, 1])
    with v1:
        ycap = float(OK.order_total_aed.quantile(.97))
        bx = OK[OK.order_total_aed <= ycap]
        fig = px.box(bx, x="restaurant_name", y="order_total_aed", color="channel_label",
                     color_discrete_map=CHANNEL_COLOR, points=False,
                     labels={"restaurant_name": "Outlet", "order_total_aed": "Order value (AED)",
                             "channel_label": "Channel"},
                     title="Order value spread by outlet and channel")
        fig.update_layout(boxmode="group", yaxis_range=[0, ycap * 1.05])
        fig.update_xaxes(tickangle=-12)
        st.plotly_chart(theme(fig, 400, xtitle="Outlet", ytitle="Order value (AED)"),
                        width="stretch")
        cap(f"The box holds the middle half of orders and the line inside is the median. "
            f"The axis is capped at the 97th percentile (AED {ycap:,.0f}) so the boxes stay "
            f"readable — a small number of catering orders run far higher and would otherwise "
            f"flatten everything. Dine-in tickets are largest because groups order together.")
    with v2:
        cum = (OK.dropna(subset=["customer_id"]).groupby("customer_id").order_total_aed.sum()
               .sort_values(ascending=False))
        share = cum.cumsum() / cum.sum()
        xs = np.arange(1, len(cum) + 1) / len(cum)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=share, mode="lines", name="Actual",
                                 line=dict(color=NAVY, width=2.6),
                                 fill="tozeroy", fillcolor=rgba(NAVY, .10)))
        fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Perfectly even",
                                 line=dict(color=SLATE, dash="dash", width=1.4)))
        t20 = float(share.values[int(len(share) * .2)])
        fig.add_vline(x=.2, line_dash="dot", line_color=GOLD)
        fig.add_annotation(x=.22, y=t20 - .10, text=f"Top 20% of customers<br>= {t20:.0%} of revenue",
                           showarrow=False, font=dict(size=10.5, color=GOLD), xanchor="left")
        fig.update_layout(title="Revenue concentration", xaxis_tickformat=".0%",
                          yaxis_tickformat=".0%")
        st.plotly_chart(theme(fig, 380, xtitle="Share of customers (ranked by spend)",
                              ytitle="Cumulative share of revenue"), width="stretch")
        cap("The further the curve bows above the diagonal, the more the business depends on a "
            "small group of customers.")

    # ---------- menu ----------
    section("1.5  Menu composition")
    oi_j = OI.merge(O[["order_id", "restaurant_name", "channel_label"]], on="order_id")
    m1, m2 = st.columns([1.25, 1])
    with m1:
        path_choice = st.radio("Hierarchy", ["Outlet → Cuisine → Course",
                                             "Cuisine → Outlet → Dish",
                                             "Channel → Outlet → Cuisine"], key="sb_lvl")
        paths = {"Outlet → Cuisine → Course": ["restaurant_name", "cuisine", "category"],
                 "Cuisine → Outlet → Dish": ["cuisine", "restaurant_name", "item_name"],
                 "Channel → Outlet → Cuisine": ["channel_label", "restaurant_name", "cuisine"]}[path_choice]
        fig = px.sunburst(oi_j, path=paths, values="line_amount_aed",
                          color_discrete_sequence=CAT,
                          title="Menu revenue hierarchy — click a segment to drill in")
        fig.update_traces(insidetextorientation="radial",
                          hovertemplate="<b>%{label}</b><br>AED %{value:,.0f}"
                                        "<br>%{percentParent} of parent<extra></extra>")
        st.plotly_chart(theme(fig, 470, legend="none"), width="stretch")
        cap("Click any ring to zoom in; click the centre to step back out.")
    with m2:
        cu = oi_j.groupby("cuisine").agg(Revenue=("line_amount_aed", "sum"),
                                         Margin=("line_margin", "sum")).sort_values("Revenue")
        fig = go.Figure()
        fig.add_trace(go.Bar(y=cu.index, x=cu.Revenue, name="Revenue", orientation="h",
                             marker_color=NAVY))
        fig.add_trace(go.Bar(y=cu.index, x=cu.Margin, name="Contribution margin",
                             orientation="h", marker_color=TEAL))
        fig.update_layout(title="Revenue and margin by cuisine", barmode="group")
        st.plotly_chart(theme(fig, 470, xtitle="AED", ytitle=""), width="stretch")
        cap("Revenue and margin do not rank identically — the gap between the bars is the food "
            "cost of each cuisine.")

    # ---------- meal plans ----------
    section("1.6  Meal-plan subscription business")
    s1, s2, s3, s4 = st.columns(4)
    with s1: kpi("Subscriptions sold", f"{len(SUB):,}", "over the period")
    with s2: kpi("Still active", f"{(SUB.status=='active').sum():,}",
                 f"{(SUB.status=='active').mean():.0%} retention to date")
    with s3: kpi("Subscription revenue", aed(SUB.revenue_aed.sum()),
                 f"{SUB.revenue_aed.sum()/max(rev+SUB.revenue_aed.sum(),1):.0%} of group revenue")
    with s4: kpi("Median weeks retained", f"{SUB.weeks_active.median():.0f}",
                 f"average {SUB.weeks_active.mean():.1f} weeks")

    mp1, mp2, mp3 = st.columns(3)
    with mp1:
        pl = SUB.groupby("plan_type").agg(Subscriptions=("sub_id", "size"),
                                          Revenue=("revenue_aed", "sum")).reset_index()
        order_ = ["Lite", "Standard", "Pro"]
        pl["plan_type"] = pd.Categorical(pl.plan_type, order_, ordered=True)
        pl = pl.sort_values("plan_type")
        fig = px.bar(pl, x="plan_type", y="Revenue", color="plan_type",
                     color_discrete_sequence=[SKY, STEEL, NAVY], text="Subscriptions",
                     title="Revenue by plan tier")
        fig.update_traces(texttemplate="%{text} subs", textposition="outside", cliponaxis=False)
        st.plotly_chart(theme(fig, 330, legend="none", xtitle="Plan tier",
                              ytitle="Revenue (AED)"), width="stretch")
    with mp2:
        sm = SUB.copy()
        sm["month"] = sm.start_date.dt.to_period("M").dt.to_timestamp()
        cnt = sm.groupby(["month", "menu_variant"]).size().reset_index(name="New subscriptions")
        fig = px.bar(cnt, x="month", y="New subscriptions", color="menu_variant",
                     color_discrete_map={"rotating": TEAL, "fixed": AMBER},
                     title="New subscriptions per month")
        fig.update_layout(barmode="stack")
        st.plotly_chart(theme(fig, 330, xtitle="Month", ytitle="New subscriptions"),
                        width="stretch")
    with mp3:
        rt = SUB.groupby("restaurant_id").agg(Subs=("sub_id", "size"),
                                              Weeks=("weeks_active", "mean")).reset_index()
        fig = px.bar(rt, x="restaurant_id", y="Weeks", color="restaurant_id",
                     color_discrete_map=REST_COLOR, text="Subs",
                     title="Average weeks retained by outlet")
        fig.update_traces(texttemplate="%{text} subs", textposition="outside", cliponaxis=False)
        st.plotly_chart(theme(fig, 330, legend="none", xtitle="Outlet",
                              ytitle="Average weeks retained"), width="stretch")
    cap("Meal plans are a materially different business from à-la-carte: contracted weekly "
        "revenue, a rotating or fixed menu, and a retention curve measured in weeks rather "
        "than orders. Section 2.4 examines why subscribers leave.")

    top_c = OI.groupby("cuisine").line_amount_aed.sum().idxmax()
    peak = OK.dow_name.value_counts().idxmax()
    insights("Descriptive findings", [
        f"<b>À-la-carte revenue is {'growing' if growth>0 else 'declining'} at "
        f"{abs(growth):.0f}%</b> comparing the second half of the period with the first.",
        f"<b>Meal plans contribute {sub_rev/(rev+sub_rev):.0%} of group revenue</b> from only "
        f"{len(SUB):,} contracts — the highest revenue per customer in the business.",
        f"<b>{top_c} is the largest cuisine by revenue</b> and <b>{peak}</b> is the busiest "
        "trading day.",
        f"<b>The top 20% of customers generate {t20:.0%} of revenue.</b> Retaining that group "
        "matters more than acquiring replacements for the rest.",
        "<b>Ramadan inverts the trading day</b> rather than shrinking it, and the four outlets "
        "operate on different channel mixes — neither is visible in a group-level average.",
    ])


# ============================================================================
# 3. DIAGNOSTIC
# ============================================================================
@st.cache_data(show_spinner=False)
def mine_rules(_oi, _o, min_sup=0.02, min_conf=0.50, min_lift=1.10):
    from mlxtend.frequent_patterns import apriori, association_rules
    out = []
    for rid in sorted(_o.restaurant_id.unique()):
        ids = _o.loc[_o.restaurant_id == rid, "order_id"]
        b = _oi[_oi.order_id.isin(ids)][["order_id", "item_name"]]
        if b.order_id.nunique() < 200:
            continue
        bm = pd.crosstab(b.order_id, b.item_name) > 0
        fi = apriori(bm, min_support=min_sup, use_colnames=True, max_len=3)
        if fi.empty:
            continue
        rl = association_rules(fi, metric="confidence", min_threshold=min_conf)
        rl = rl[rl.lift > min_lift].copy()
        if len(rl):
            rl["restaurant_id"] = rid
            rl["antecedent"] = rl.antecedents.apply(lambda s: ", ".join(sorted(s)))
            rl["consequent"] = rl.consequents.apply(lambda s: ", ".join(sorted(s)))
            out.append(rl[["restaurant_id", "antecedent", "consequent",
                           "support", "confidence", "lift"]])
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame()


def rule_network(rules, title, height=440):
    """Bipartite association graph. No external graph library required."""
    if rules is None or len(rules) == 0:
        return None
    r = rules.copy()
    lefts = list(dict.fromkeys(r.antecedent))
    rights = list(dict.fromkeys(r.consequent))
    # nodes appearing on both sides are placed once, on the left
    rights = [x for x in rights if x not in lefts]

    def ypos(items):
        n = len(items)
        return {v: (0.5 if n == 1 else 1 - i / (n - 1)) for i, v in enumerate(items)}

    yl, yr = ypos(lefts), ypos(rights)
    px_, py_, plabel, psize, pcolor = [], [], [], [], []
    deg = {}
    for _, row in r.iterrows():
        deg[row.antecedent] = deg.get(row.antecedent, 0) + 1
        deg[row.consequent] = deg.get(row.consequent, 0) + 1
    for v in lefts:
        px_.append(0.0); py_.append(yl[v]); plabel.append(v)
        psize.append(14 + 5 * deg.get(v, 1)); pcolor.append(NAVY)
    for v in rights:
        px_.append(1.0); py_.append(yr[v]); plabel.append(v)
        psize.append(14 + 5 * deg.get(v, 1)); pcolor.append(GOLD)

    fig = go.Figure()
    lift_min, lift_max = r.lift.min(), max(r.lift.max(), r.lift.min() + 1e-6)
    for _, row in r.iterrows():
        x0, y0 = 0.0, yl[row.antecedent]
        x1 = 1.0 if row.consequent in yr else 0.0
        y1 = yr.get(row.consequent, yl.get(row.consequent, .5))
        strength = (row.lift - lift_min) / (lift_max - lift_min)
        fig.add_trace(go.Scatter(
            x=[x0, (x0 + x1) / 2, x1], y=[y0, (y0 + y1) / 2, y1],
            mode="lines", line=dict(color=rgba(STEEL, .25 + .55 * strength),
                                    width=1 + 3.2 * strength),
            hoverinfo="text",
            hovertext=f"{row.antecedent} → {row.consequent}<br>"
                      f"confidence {row.confidence:.0%} · lift {row.lift:.2f}×",
            showlegend=False))
    fig.add_trace(go.Scatter(
        x=px_, y=py_, mode="markers+text", text=plabel,
        textposition=["middle left"] * len(lefts) + ["middle right"] * len(rights),
        textfont=dict(size=10, color=INK),
        marker=dict(size=psize, color=pcolor, line=dict(color="white", width=1.5)),
        hovertext=[f"{v} — in {deg.get(v,0)} rules" for v in plabel],
        hoverinfo="text", showlegend=False))
    fig.update_layout(title=title,
                      xaxis=dict(visible=False, range=[-0.55, 1.55]),
                      yaxis=dict(visible=False, range=[-0.12, 1.12]))
    fig.add_annotation(x=0, y=1.09, text="<b>Ordered</b>", showarrow=False,
                       font=dict(size=11, color=NAVY))
    fig.add_annotation(x=1, y=1.09, text="<b>Usually added</b>", showarrow=False,
                       font=dict(size=11, color=GOLD))
    return fig


def page_diagnostic():
    page_head("Stage 2 of 4", "Diagnostic Analysis",
              "Root causes behind the descriptive picture: what drives delivery performance, "
              "which dishes actually earn money, how items sell together, and why subscribers "
              "cancel.", stage=1)

    dl = OK[(OK.order_channel == "delivery") & OK.total_min.notna()].copy()
    c = st.columns(4)
    if len(dl):
        with c[0]: kpi("Median delivery time", f"{dl.total_min.median():.0f} min", "order to door")
        with c[1]: kpi("Orders arriving late", f"{dl.is_late.mean():.0%}",
                       "more than 10 min past promise")
        with c[2]: kpi("Kitchen share of time", f"{dl.kitchen_min.median()/max(dl.total_min.median(),1):.0%}",
                       f"{dl.kitchen_min.median():.0f} min typical")
        with c[3]: kpi("Travel share of time", f"{dl.rider_min.median()/max(dl.total_min.median(),1):.0%}",
                       f"{dl.rider_min.median():.0f} min typical")

    # ---------- 2.1 delivery decomposition ----------
    section("2.1  Delivery performance decomposition")
    note("Every delivery splits into two stages: preparation in the kitchen, then travel to the "
         "customer. A single delivery-time figure can only tell you an order was slow. "
         "Separating the stages identifies which team owns the problem.")
    if len(dl) == 0:
        st.info("No delivery orders in the current selection. Add the Delivery channel to view "
                "this section.")
    else:
        d1, d2 = st.columns([1.45, 1])
        with d1:
            view = st.radio("View", ["Weekly trend", "By hour of day"], horizontal=True,
                            key="diag_gran")
            if view == "Weekly trend":
                wk = (dl.set_index("placed_at").groupby("restaurant_name")
                      [["kitchen_min", "rider_min"]].resample("W").mean().reset_index())
                fig = make_subplots(rows=1, cols=2, shared_yaxes=True, horizontal_spacing=.07,
                                    subplot_titles=("Kitchen preparation time", "Travel time"))
                for i, rname in enumerate(sorted(wk.restaurant_name.unique())):
                    s = wk[wk.restaurant_name == rname]
                    fig.add_trace(go.Scatter(x=s.placed_at, y=s.kitchen_min, name=rname,
                                             line=dict(color=CAT[i % len(CAT)], width=2)), 1, 1)
                    fig.add_trace(go.Scatter(x=s.placed_at, y=s.rider_min, name=rname,
                                             showlegend=False,
                                             line=dict(color=CAT[i % len(CAT)], width=2)), 1, 2)
                fig.update_yaxes(title_text="Minutes", row=1, col=1)
                fig.update_layout(title="Delivery stages, weekly average")
                fig.update_annotations(font_size=12)
            else:
                hh = dl.groupby("hour")[["kitchen_min", "rider_min"]].mean().reset_index()
                fig = go.Figure()
                fig.add_trace(go.Bar(x=hh.hour, y=hh.kitchen_min, name="Kitchen preparation",
                                     marker_color=NAVY))
                fig.add_trace(go.Bar(x=hh.hour, y=hh.rider_min, name="Travel",
                                     marker_color=GOLD))
                fig.update_layout(barmode="stack", title="Where the minutes go, by hour")
            st.plotly_chart(theme(fig, 400, xtitle="", ytitle="Minutes"),
                            width="stretch")
        with d2:
            cr = dl[(dl.restaurant_id == "R_B") & dl.placed_at.between("2026-01-12", "2026-01-26")]
            nm = dl[(dl.restaurant_id == "R_B") & ~dl.placed_at.between("2026-01-12", "2026-01-26")]
            if len(cr) > 5 and len(nm) > 5:
                cmp_ = pd.DataFrame({
                    "Stage": ["Kitchen", "Travel", "Kitchen", "Travel"],
                    "Period": ["Baseline", "Baseline", "Incident window", "Incident window"],
                    "Minutes": [nm.kitchen_min.mean(), nm.rider_min.mean(),
                                cr.kitchen_min.mean(), cr.rider_min.mean()]})
                fig = px.bar(cmp_, x="Stage", y="Minutes", color="Period", barmode="group",
                             color_discrete_map={"Baseline": NAVY, "Incident window": CORAL},
                             text_auto=".0f", title="Downtown outlet, January 2026 incident")
                st.plotly_chart(theme(fig, 400, xtitle="Delivery stage", ytitle="Average minutes"),
                                width="stretch")
                cap(f"Kitchen time barely moved ({nm.kitchen_min.mean():.0f} → "
                    f"{cr.kitchen_min.mean():.0f} min) while travel time rose sharply "
                    f"({nm.rider_min.mean():.0f} → {cr.rider_min.mean():.0f} min). Delivery "
                    f"ratings fell from {nm.rating_delivery.mean():.1f} to "
                    f"{cr.rating_delivery.mean():.1f}. This was a courier failure, not a "
                    "kitchen one.")
            else:
                st.info("Include January 2026 and the Downtown outlet to isolate the "
                        "courier incident.")

        b1, b2 = st.columns([1.35, 1])
        with b1:
            by = st.selectbox("Compare delivery time across", ["Outlet", "Daypart", "Weekday"],
                              key="box_by")
            col = {"Outlet": "restaurant_name", "Daypart": "daypart", "Weekday": "dow_name"}[by]
            fig = px.box(dl, x=col, y="total_min", color=col, points=False,
                         color_discrete_sequence=CAT,
                         title=f"Delivery time distribution by {by.lower()}")
            st.plotly_chart(theme(fig, 370, legend="none", xtitle=by,
                                  ytitle="Minutes, order to door"), width="stretch")
            cap("A tall box means inconsistent service. Customers notice unpredictability more "
                "than they notice a slightly longer average.")
        with b2:
            rate = dl.groupby(["restaurant_id", "restaurant_name"]).agg(
                late=("is_late", "mean"), rating=("rating_delivery", "mean"),
                n=("order_id", "size")).reset_index()
            fig = px.scatter(rate, x="late", y="rating", size="n", color="restaurant_id",
                             color_discrete_map=REST_COLOR, size_max=48, text="restaurant_name",
                             title="Late deliveries against customer rating")
            fig.update_traces(textposition="top center", textfont=dict(size=10))
            fig.update_layout(xaxis_tickformat=".0%")
            st.plotly_chart(theme(fig, 370, legend="none", xtitle="Share of orders late",
                                  ytitle="Average delivery rating"), width="stretch")
            cap("Bottom-right is the problem quadrant: frequently late and customers are "
                "scoring it accordingly.")

    # ---------- 2.2 menu economics ----------
    section("2.2  Menu profitability")
    note("Revenue is a vanity metric in food service. A dish can sell constantly and contribute "
         "very little once ingredients are paid for. Because food cost is recorded per item, "
         "every dish can be placed commercially.")
    item = OI.groupby(["item_name", "restaurant_id", "cuisine", "category"]).agg(
        units=("quantity", "sum"), revenue=("line_amount_aed", "sum"),
        margin=("line_margin", "sum")).reset_index()
    item["margin_per_unit"] = item.margin / item.units
    pc, mc = item.units.median(), item.margin_per_unit.median()
    item["Class"] = np.select(
        [(item.units >= pc) & (item.margin_per_unit >= mc),
         (item.units >= pc) & (item.margin_per_unit < mc),
         (item.units < pc) & (item.margin_per_unit >= mc)],
        ["Star", "Workhorse", "Hidden gem"], default="Underperformer")
    CLS = {"Star": TEAL, "Workhorse": AMBER, "Hidden gem": NAVY, "Underperformer": CORAL}
    m1, m2 = st.columns([1.5, 1])
    with m1:
        fig = px.scatter(item, x="units", y="margin_per_unit", color="Class", size="revenue",
                         size_max=40, hover_name="item_name", color_discrete_map=CLS,
                         title="Menu engineering matrix — popularity against profit per plate")
        fig.add_vline(x=pc, line_dash="dot", line_color=SLATE)
        fig.add_hline(y=mc, line_dash="dot", line_color=SLATE)
        st.plotly_chart(theme(fig, 430, xtitle="Plates sold", ytitle="Profit per plate (AED)"),
                        width="stretch")
        cap("<b>Star</b> — sells well and earns well; protect it. <b>Workhorse</b> — popular but "
            "thin; reprice or re-cost. <b>Hidden gem</b> — profitable but overlooked; promote it. "
            "<b>Underperformer</b> — neither; a candidate to remove.")
    with m2:
        summ = item.groupby("Class").agg(Dishes=("item_name", "size"),
                                         Profit=("margin", "sum")).reset_index()
        fig = px.bar(summ.sort_values("Profit"), x="Profit", y="Class", orientation="h",
                     color="Class", color_discrete_map=CLS, text="Dishes",
                     title="Profit contribution by menu class")
        fig.update_traces(texttemplate="%{text} dishes", textposition="outside", cliponaxis=False)
        st.plotly_chart(theme(fig, 430, legend="none", xtitle="Total contribution (AED)",
                              ytitle=""), width="stretch")

    # ---------- 2.3 association rules ----------
    section("2.3  Menu association rule mining")
    note("Association rule mining searches every basket for dishes that sell together more often "
         "than chance would produce. A rule reads <i>{A} → {B}</i>: customers who order A usually "
         "add B.<br><br>"
         "<b>Support</b> — how often the combination appears across all baskets. High support "
         "means the rule affects many orders.<br>"
         "<b>Confidence</b> — of the baskets containing A, the share that also contain B. This is "
         "the reliability of the rule.<br>"
         "<b>Lift</b> — confidence divided by how often B appears anyway. Lift of 1.0 means no "
         "relationship; above 1.0 means a genuine affinity worth building a bundle around.")

    ctl1, ctl2, ctl3, ctl4 = st.columns(4)
    with ctl1:
        rsel = st.selectbox("Outlet", ["All outlets"] + sorted(O.restaurant_id.unique()),
                            key="arm_rest")
    with ctl2:
        min_sup = st.slider("Minimum support", 0.01, 0.10, 0.02, 0.005, key="arm_sup",
                            format="%.3f")
    with ctl3:
        min_conf = st.slider("Minimum confidence", 0.20, 0.90, 0.50, 0.05, key="arm_conf")
    with ctl4:
        min_lift = st.slider("Minimum lift", 1.0, 3.0, 1.10, 0.05, key="arm_lift")

    O_r = O if rsel == "All outlets" else O[O.restaurant_id == rsel]
    OI_r = OI[OI.order_id.isin(O_r.order_id)]
    rules = mine_rules(OI_r, O_r, min_sup, min_conf, min_lift)

    if len(rules) == 0:
        st.warning("No rules clear these thresholds. Lower the minimum support or confidence.")
    else:
        k = st.columns(4)
        with k[0]: kpi("Rules found", f"{len(rules):,}", "clearing all three thresholds")
        with k[1]: kpi("Strongest lift", f"{rules.lift.max():.2f}×",
                       "most surprising pairing")
        with k[2]: kpi("Highest confidence", f"{rules.confidence.max():.0%}",
                       "most reliable pairing")
        with k[3]: kpi("Widest reach", f"{rules.support.max():.1%}",
                       "share of baskets covered")

        n1, n2 = st.columns([1.2, 1])
        with n1:
            netfig = rule_network(rules.nlargest(14, "lift"),
                                  "Association network — width and shade show lift")
            if netfig:
                st.plotly_chart(theme(netfig, 470, legend="none"), width="stretch")
                cap("Blue nodes on the left are the dishes customers order; gold nodes on the "
                    "right are what they add alongside. Thicker, darker links carry higher lift. "
                    "Larger circles appear in more rules, so they anchor the most bundles.")
        with n2:
            fig = px.scatter(rules, x="support", y="confidence", size="lift", color="lift",
                             color_continuous_scale=[SKY, STEEL, NAVY, INK], size_max=28,
                             hover_data={"antecedent": True, "consequent": True,
                                         "support": ":.2%", "confidence": ":.0%", "lift": ":.2f"},
                             title="Support against confidence (size and colour = lift)")
            fig.update_layout(coloraxis_colorbar=dict(title="Lift", thickness=12),
                              xaxis_tickformat=".1%", yaxis_tickformat=".0%")
            st.plotly_chart(theme(fig, 470, legend="none", xtitle="Support (share of baskets)",
                                  ytitle="Confidence"), width="stretch")
            cap("Upper-right rules are both reliable and widespread — the safest bundles to "
                "launch. High-lift rules in the lower-left are interesting but affect few orders.")

        b1, b2 = st.columns(2)
        with b1:
            top = rules.nlargest(12, "lift").copy()
            top["label"] = (top.antecedent.str.slice(0, 24) + "  →  "
                            + top.consequent.str.slice(0, 22))
            fig = px.bar(top.sort_values("lift"), x="lift", y="label", orientation="h",
                         color="confidence", color_continuous_scale=[SKY, NAVY],
                         title="Top 12 rules by lift")
            fig.add_vline(x=1.0, line_dash="dash", line_color=CORAL)
            fig.update_layout(coloraxis_colorbar=dict(title="Confidence", thickness=12,
                                                      tickformat=".0%"))
            fig.update_yaxes(tickfont=dict(size=9.5))
            st.plotly_chart(theme(fig, 430, legend="none", xtitle="Lift (× more likely than chance)",
                                  ytitle=""), width="stretch")
        with b2:
            topc = rules.nlargest(12, "support").copy()
            topc["label"] = (topc.antecedent.str.slice(0, 24) + "  →  "
                             + topc.consequent.str.slice(0, 22))
            fig = px.bar(topc.sort_values("support"), x="support", y="label", orientation="h",
                         color="lift", color_continuous_scale=[SKY, GOLD],
                         title="Top 12 rules by reach (support)")
            fig.update_layout(xaxis_tickformat=".1%",
                              coloraxis_colorbar=dict(title="Lift", thickness=12))
            fig.update_yaxes(tickfont=dict(size=9.5))
            st.plotly_chart(theme(fig, 430, legend="none", xtitle="Support (share of baskets)",
                                  ytitle=""), width="stretch")
        cap("Lift ranks rules by surprise; support ranks them by how many orders they touch. "
            "A bundle worth launching usually needs both — the two charts rarely agree on the "
            "top item, and that disagreement is the point.")

        st.markdown("**All rules clearing the thresholds**")
        tab = rules.sort_values("lift", ascending=False)[
            ["restaurant_id", "antecedent", "consequent", "support", "confidence", "lift"]].copy()
        tab.columns = ["Outlet", "When they order", "They usually add",
                       "Support", "Confidence", "Lift"]
        st.dataframe(tab.style.format({"Support": "{:.2%}", "Confidence": "{:.0%}",
                                       "Lift": "{:.2f}×"})
                     .background_gradient(subset=["Lift"], cmap="YlGnBu"),
                     hide_index=True, width="stretch", height=300)
        st.download_button("Download rules (CSV)", tab.to_csv(index=False),
                           "association_rules.csv", "text/csv")

    # ---------- 2.4 meal plan churn ----------
    section("2.4  Meal-plan cancellation analysis")
    q1, q2, q3 = st.columns(3)
    with q1:
        vr = SUB.groupby("menu_variant").agg(
            Subscriptions=("sub_id", "size"),
            Cancelled=("status", lambda x: (x == "cancelled").mean()),
            Weeks=("weeks_active", "mean")).reset_index()
        fig = px.bar(vr, x="menu_variant", y="Cancelled", color="menu_variant",
                     color_discrete_map={"rotating": TEAL, "fixed": AMBER},
                     text_auto=".0%", title="Cancellation rate by menu type")
        fig.update_layout(yaxis_tickformat=".0%")
        st.plotly_chart(theme(fig, 340, legend="none", xtitle="Menu type",
                              ytitle="Share cancelled"), width="stretch")
    with q2:
        fig = px.bar(vr, x="menu_variant", y="Weeks", color="menu_variant",
                     color_discrete_map={"rotating": TEAL, "fixed": AMBER},
                     text_auto=".1f", title="Average weeks retained by menu type")
        st.plotly_chart(theme(fig, 340, legend="none", xtitle="Menu type",
                              ytitle="Weeks retained"), width="stretch")
    with q3:
        rs = SUB.cancellation_reason.value_counts().sort_values().reset_index()
        rs.columns = ["Reason", "Subscriptions"]
        fig = px.bar(rs, x="Subscriptions", y="Reason", orientation="h",
                     color_discrete_sequence=[CORAL], title="Stated reason for cancelling")
        st.plotly_chart(theme(fig, 340, legend="none", xtitle="Subscriptions", ytitle=""),
                        width="stretch")
    gap_ = (vr.loc[vr.menu_variant == "fixed", "Cancelled"].values[0]
            - vr.loc[vr.menu_variant == "rotating", "Cancelled"].values[0]) * 100 \
        if len(vr) == 2 else 0
    cap(f"Rotating menus retain subscribers {gap_:.0f} percentage points better than fixed ones, "
        "and 'menu repetitive' is a leading cancellation reason on fixed plans. Note this is an "
        "observed difference, not a controlled experiment — the rotating outlets also differ in "
        "price tier and location.")

    dead = int((item.Class == "Underperformer").sum())
    gem = int((item.Class == "Hidden gem").sum())
    late_worst = dl.groupby("restaurant_name").is_late.mean().idxmax() if len(dl) else "—"
    insights("Diagnostic findings", [
        f"<b>Travel, not cooking, dominates delivery time</b> — roughly "
        f"{dl.rider_min.median()/max(dl.total_min.median(),1):.0%} of the journey. Investment in "
        "kitchen speed alone would barely change what the customer experiences." if len(dl) else
        "<b>Delivery analysis requires the Delivery channel to be selected.</b>",
        f"<b>{late_worst} carries the weakest delivery reliability</b> in the current selection, "
        "and its ratings track that.",
        "<b>The January Downtown incident was a courier failure.</b> Kitchen times never moved. "
        "Without separating the two stages the kitchen would have taken the blame.",
        f"<b>{dead} dishes contribute almost no profit while {gem} profitable dishes are rarely "
        "ordered</b> — a menu design and staff recommendation problem, not a kitchen one.",
        f"<b>Fixed menus lose subscribers faster than rotating ones</b> ({gap_:.0f}pp difference), "
        "with menu fatigue cited directly in cancellation reasons.",
    ])
    insights("Recommended actions", [
        "<b>Address travel time first</b> — review courier partners and tighten delivery radii at "
        "the weakest outlet before investing in kitchen equipment.",
        "<b>Introduce a service-level alert</b> so a sustained rise in travel time is escalated "
        "within days rather than discovered in the ratings.",
        f"<b>Rework the menu</b>: remove or re-cost the {dead} underperformers and give the "
        f"{gem} hidden gems better placement and a server prompt.",
        "<b>Launch bundles from the association rules above</b>, starting with the highest-lift "
        "pairings that already have meaningful support.",
        "<b>Trial a rotating menu on the fixed-menu plans</b> to test whether the retention gap "
        "survives when price tier and location are held constant.",
    ], kind="act")


# ============================================================================
# 4. SEGMENTATION
# ============================================================================
def page_segments():
    page_head("Supporting analysis", "Customer Segmentation",
              "K-Means clustering on recency, frequency, monetary value and average order size, "
              "reduced to three dimensions for inspection.")

    seg = M["segments"]
    if sel_zone:
        seg = seg[seg.home_zone.isin(sel_zone)]
    if len(seg) == 0:
        st.warning("No customers match the current filters."); return

    counts = seg.segment.value_counts()
    revs = seg.groupby("segment").monetary.sum()
    c = st.columns(4)
    with c[0]: kpi("Customers clustered", f"{len(seg):,}", "two or more orders")
    for i, s in enumerate(["Champions", "Regulars", "Lapsing"]):
        if s in counts.index:
            with c[i + 1]:
                kpi(s, f"{counts[s]:,}",
                    f"{counts[s]/len(seg):.0%} of base · {revs.get(s,0)/max(revs.sum(),1):.0%} of revenue")

    section("3.1  Determining the number of clusters")
    e1, e2 = st.columns(2)
    ks, inertia = M["elbow"]
    with e1:
        fig = go.Figure(go.Scatter(x=ks, y=inertia, mode="lines+markers",
                                   line=dict(color=NAVY, width=2.6), marker=dict(size=8)))
        fig.add_vline(x=3, line_dash="dash", line_color=GOLD)
        fig.add_annotation(x=3.05, y=max(inertia) * .92, text="Selected: k = 3",
                           showarrow=False, font=dict(size=11, color=GOLD), xanchor="left")
        fig.update_layout(title="Elbow method")
        st.plotly_chart(theme(fig, 330, legend="none", xtitle="Number of clusters (k)",
                              ytitle="Within-cluster sum of squares"), width="stretch")
    with e2:
        fig = go.Figure(go.Scatter(x=ks, y=M["sils"], mode="lines+markers",
                                   line=dict(color=TEAL, width=2.6), marker=dict(size=8)))
        fig.add_vline(x=3, line_dash="dash", line_color=GOLD)
        fig.update_layout(title="Silhouette score")
        st.plotly_chart(theme(fig, 330, legend="none", xtitle="Number of clusters (k)",
                              ytitle="Average silhouette"), width="stretch")
    cap("Each additional cluster explains progressively less variation. Three clusters is both "
        "near the elbow and the number a marketing team can act on. Silhouette values around "
        "0.3 are normal for customer data — behaviour is a continuum, not three separate species.")

    section("3.2  Segment profiles")
    CF = ["recency", "frequency", "monetary", "avg_order_value"]
    PF = ["avg_items", "pct_delivery", "pct_promo", "cuisine_variety"]
    prof = seg.groupby("segment")[CF + PF].mean()
    LBL = {"recency": "Days since last order", "frequency": "Orders placed",
           "monetary": "Total spend", "avg_order_value": "Spend per order",
           "avg_items": "Items per order", "pct_delivery": "Delivery share",
           "pct_promo": "Discount usage", "cuisine_variety": "Cuisine variety"}

    s1, s2 = st.columns([1, 1.1])
    with s1:
        # scale each axis 0..max across ALL segments so every segment keeps visible area
        radar = prof[CF + PF].copy()
        radar_n = radar / radar.max()
        axes = [LBL[c] for c in radar.columns]
        fig = go.Figure()
        for sname in ["Champions", "Regulars", "Lapsing"]:
            if sname not in radar_n.index:
                continue
            v = list(radar_n.loc[sname].values)
            fig.add_trace(go.Scatterpolar(
                r=v + v[:1], theta=axes + axes[:1], fill="toself", name=sname,
                line=dict(color=SEG_COLOR[sname], width=2.4),
                fillcolor=rgba(SEG_COLOR[sname], .16)))
        fig.update_layout(title="Segment behaviour profile",
                          polar=dict(radialaxis=dict(visible=True, range=[0, 1],
                                                     showticklabels=False, gridcolor=MIST),
                                     angularaxis=dict(tickfont=dict(size=10))))
        st.plotly_chart(theme(fig, 430), width="stretch")
        cap("Each axis is scaled against the highest-scoring segment, so all three remain "
            "visible. A high score on 'days since last order' is unfavourable — that axis is "
            "where Lapsing stands out.")
    with s2:
        tbl = seg.groupby("segment").agg(**{
            "Customers": ("customer_id", "size"),
            "Avg orders": ("frequency", "mean"),
            "Avg spend (AED)": ("monetary", "mean"),
            "Spend per order (AED)": ("avg_order_value", "mean"),
            "Days since last order": ("recency", "mean")}).round(1).reset_index()
        tbl.columns = ["Segment"] + list(tbl.columns[1:])
        st.dataframe(tbl, hide_index=True, width="stretch")

        rr = seg.merge(M["scored"][["customer_id", "churn_probability"]],
                       on="customer_id", how="left")
        risk = rr.groupby("segment").churn_probability.mean().reset_index()
        fig = px.bar(risk, x="segment", y="churn_probability", color="segment",
                     color_discrete_map=SEG_COLOR, text_auto=".0%",
                     title="Average predicted churn risk by segment")
        fig.update_layout(yaxis_tickformat=".0%")
        st.plotly_chart(theme(fig, 300, legend="none", xtitle="Segment",
                              ytitle="Predicted churn risk"), width="stretch")

    section("3.3  Segments in three dimensions")
    v1, v2 = st.columns([1.35, 1])
    with v1:
        samp = seg.sample(min(2500, len(seg)), random_state=42)
        fig = px.scatter_3d(samp, x="PC1", y="PC2", z="PC3", color="segment",
                            color_discrete_map=SEG_COLOR, opacity=.62,
                            hover_data={"frequency": True, "monetary": ":.0f",
                                        "recency": True, "PC1": False, "PC2": False, "PC3": False},
                            title="Principal component view — drag to rotate")
        fig.update_traces(marker=dict(size=3.2))
        fig.update_layout(scene=dict(
            xaxis_title=f"PC1 ({M['explained'][0]:.0%})",
            yaxis_title=f"PC2 ({M['explained'][1]:.0%})",
            zaxis_title=f"PC3 ({M['explained'][2]:.0%})"))
        st.plotly_chart(theme(fig, 460), width="stretch")
        cap(f"Four behavioural measures compressed into three axes, retaining "
            f"{M['explained'].sum():.0%} of the information. Where the clouds meet, customers sit "
            "genuinely between two types.")
    with v2:
        zsum = (seg.groupby("home_zone").agg(Customers=("customer_id", "size"),
                                             Spend=("monetary", "mean")).reset_index()
                .merge(zones, left_on="home_zone", right_on="zone"))
        lap = (seg[seg.segment == "Lapsing"].groupby("home_zone").size()
               .rename("Lapsing").reset_index())
        zsum = zsum.merge(lap, on="home_zone", how="left").fillna({"Lapsing": 0})
        zsum["Lapsing share"] = (zsum.Lapsing / zsum.Customers).round(3)
        fig = px.scatter_map(zsum, lat="latitude", lon="longitude", size="Customers",
                             color="Lapsing share", hover_name="home_zone",
                             color_continuous_scale=[TEAL, GOLD, CORAL], size_max=34, zoom=9.2,
                             map_style="carto-positron",
                             title="Customer base by home area (colour = share lapsing)")
        fig.update_layout(coloraxis_colorbar=dict(title="Lapsing<br>share", thickness=12))
        st.plotly_chart(theme(fig, 460, legend="none"), width="stretch")
        cap("Bubble size is the number of customers; red areas are losing a larger share of them.")

    section("3.4  Acquisition channel quality")
    ac = seg.groupby("acquisition_channel").agg(
        Customers=("customer_id", "size"), Value=("monetary", "mean"),
        Orders=("frequency", "mean")).reset_index()
    lab = feat_all[feat_all.churned >= 0]
    ac = ac.merge(lab.groupby("acquisition_channel").churned.mean().rename("Churn").reset_index(),
                  on="acquisition_channel", how="left")
    fig = px.scatter(ac, x="Churn", y="Value", size="Customers", color="acquisition_channel",
                     size_max=52, text="acquisition_channel", color_discrete_sequence=CAT,
                     title="Acquisition channel: churn rate against customer value")
    fig.add_vline(x=float(ac.Churn.mean()), line_dash="dot", line_color=SLATE)
    fig.add_hline(y=float(ac.Value.mean()), line_dash="dot", line_color=SLATE)
    fig.update_traces(textposition="top center", textfont=dict(size=10))
    fig.update_layout(xaxis_tickformat=".0%")
    st.plotly_chart(theme(fig, 400, legend="none", xtitle="Share of customers who stop ordering",
                          ytitle="Average lifetime spend (AED)"), width="stretch")
    cap("Bubble size is customer volume. Upper-left is the target quadrant: valuable customers "
        "who stay. Lower-right buys traffic that does not return.")

    best_ch = ac.loc[ac.Churn.idxmin(), "acquisition_channel"]
    worst_ch = ac.loc[ac.Churn.idxmax(), "acquisition_channel"]
    champ_rev = revs.get("Champions", 0) / max(revs.sum(), 1)
    insights("Segmentation findings", [
        f"<b>Champions are {counts.get('Champions',0)/len(seg):.0%} of the base but "
        f"{champ_rev:.0%} of revenue.</b> Losing one is equivalent to losing several "
        "average customers.",
        f"<b>{best_ch} produces the most loyal customers; {worst_ch} the least.</b> That is an "
        "acquisition budget decision as much as a retention one.",
        "<b>Segments overlap at their boundaries.</b> They are reliable for messaging and offer "
        "design, not for hard rules about an individual — which is why the next stage scores "
        "customers one by one.",
        "<b>Lapsing customers concentrate in identifiable areas</b>, so local service quality is "
        "worth checking before assuming a pricing or product cause.",
    ])


# ============================================================================
# 5. PREDICTIVE
# ============================================================================
def cm_figure(cm, title, height=330):
    tn, fp, fn, tp = cm.ravel()
    pct = cm / cm.sum() * 100
    txt = [[f"<b>{cm[i][j]:,}</b><br>{pct[i][j]:.1f}%" for j in range(2)] for i in range(2)]
    fig = go.Figure(go.Heatmap(
        z=cm, text=txt, texttemplate="%{text}",
        x=["Predicted: retained", "Predicted: churn"],
        y=["Actual: retained", "Actual: churn"],
        colorscale=[[0, "#FFFFFF"], [1, NAVY]], showscale=False,
        textfont=dict(size=13, color=INK)))
    fig.update_layout(title=title, yaxis=dict(autorange="reversed"))
    return fig


def page_predictive():
    page_head("Stage 3 of 4", "Predictive Analysis",
              "Five classification algorithms trained to identify customers who will stop "
              "ordering. Trained on customers whose outcome is already known and evaluated on "
              "customers the models have never seen.", stage=2)

    tc1, tc2 = st.columns([1.15, 2])
    with tc1:
        st.radio("**Model training method**", ["80 / 20 split", "GridSearchCV (5-fold)"],
                 key="train_mode", horizontal=False,
                 help="GridSearchCV searches a hyperparameter grid with 5-fold cross-validation. "
                      "It takes roughly 30 seconds longer on first run.")
    with tc2:
        st.markdown(
            f"<div class='note' style='margin-top:1.9rem'><b>80 / 20 split</b> trains once on 80% "
            f"of customers and reports performance on the unseen 20%. "
            f"<b>GridSearchCV</b> additionally searches hyperparameters using 5-fold "
            f"cross-validation inside the training set, then reports on the same unseen 20%. "
            f"Currently running: <b>{'GridSearchCV' if TUNED else '80 / 20 split'}</b>.</div>",
            unsafe_allow_html=True)

    met, scored, best = M["metrics"], M["scored"], M["best"]
    yte, preds = M["yte"], M["preds"]

    c = st.columns(5)
    with c[0]: kpi("Training method", "GridSearchCV" if TUNED else "80 / 20 split",
                   "5-fold cross-validated" if TUNED else "stratified hold-out")
    with c[1]: kpi("Best algorithm", best.replace(" Regression", "").replace(" Boosting", " Boost"),
                   "selected on AUC")
    _base = 1 - float(np.mean(M["yte"]))
    with c[2]: kpi("Test accuracy", f"{met.loc[best,'Test accuracy']:.1%}",
                   f"no-skill baseline {_base:.1%}")
    with c[3]: kpi("AUC", f"{met.loc[best,'AUC']:.3f}", "target > 0.75")
    with c[4]: kpi("Customers scored", f"{len(scored):,}",
                   f"{M['n_train']:,} train / {M['n_test']:,} test")

    section("4.1  Algorithm comparison")
    note(f"<b>Accuracy</b> is how often the model is right — but read it against the "
         f"<b>no-skill baseline of {_base:.1%}</b>, which is what you would score by predicting "
         f"that nobody ever churns. <b>Precision</b> is how many flagged customers really do "
         f"leave; <b>recall</b> is how many of the actual leavers were caught. <b>AUC</b> is the "
         f"honest headline here: the chance a randomly chosen leaver scores above a randomly "
         f"chosen stayer, and it is unaffected by class imbalance. <b>Overfit gap</b> is the drop "
         f"from training to unseen data — a large gap means the model memorised rather than "
         f"learned. All figures below use a 0.50 threshold; Section 4.4 tunes it.")
    p1, p2 = st.columns([1.25, 1])
    with p1:
        show = met.copy(); show.index.name = "Algorithm"
        show.insert(2, "vs baseline", show["Test accuracy"] - _base)
        st.dataframe(
            show.style.format({c_: "{:.1%}" for c_ in
                               ["Train accuracy", "Test accuracy", "Precision", "Recall", "F1"]}
                              | {"AUC": "{:.3f}", "Overfit gap": "{:+.3f}",
                                 "vs baseline": "{:+.1%}"})
            .background_gradient(subset=["AUC"], cmap="Greens")
            .background_gradient(subset=["Overfit gap"], cmap="Reds"),
            width="stretch")
        if TUNED:
            with st.expander("Selected hyperparameters"):
                st.dataframe(pd.DataFrame(M["params"]).T, width="stretch")
    with p2:
        fig = go.Figure()
        for i, (nm_, (fpr, tpr, auc)) in enumerate(M["roc"].items()):
            fig.add_trace(go.Scatter(x=fpr, y=tpr, name=f"{nm_} ({auc:.3f})",
                                     line=dict(color=CAT[i % len(CAT)], width=2.3)))
        fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], name="Random baseline",
                                 line=dict(color=SLATE, dash="dash", width=1.4)))
        fig.update_layout(title="ROC curves — all algorithms")
        st.plotly_chart(theme(fig, 420, xtitle="False positive rate",
                              ytitle="True positive rate"), width="stretch")

    section("4.2  Confusion matrices")
    algo = st.selectbox("Algorithm", list(met.index),
                        index=list(met.index).index(best), key="cm_algo")
    thr = st.slider("Classification threshold", 0.10, 0.90, 0.50, 0.05, key="cm_thr",
                    help="Customers scoring above this are predicted to churn.")
    from sklearn.metrics import confusion_matrix, precision_score, recall_score, accuracy_score
    ytr = M["ytr"]
    cm_tr = confusion_matrix(ytr, (preds[algo]["tr"] >= thr).astype(int))
    cm_te = confusion_matrix(yte, (preds[algo]["te"] >= thr).astype(int))
    x1, x2, x3 = st.columns([1, 1, 1])
    with x1:
        st.plotly_chart(theme(cm_figure(cm_tr, f"{algo} — training data"), 330, legend="none"),
                        width="stretch")
    with x2:
        st.plotly_chart(theme(cm_figure(cm_te, f"{algo} — unseen test data"), 330, legend="none"),
                        width="stretch")
    with x3:
        tn, fp, fn, tp = cm_te.ravel()
        st.markdown(f"""
<div class="kpi" style="height:auto">
<div class="kpi-l">Reading the test matrix</div>
<div style="font-size:.86rem;line-height:1.8;margin-top:.4rem">
<b>{tp:,}</b> churners correctly identified<br>
<b>{fn:,}</b> churners missed — lost silently<br>
<b>{fp:,}</b> loyal customers flagged in error — each costs an unnecessary offer<br>
<b>{tn:,}</b> loyal customers correctly left alone
</div>
<div style="margin-top:.7rem;font-size:.86rem">
Accuracy <b>{accuracy_score(yte,(preds[algo]['te']>=thr).astype(int)):.1%}</b> ·
Precision <b>{precision_score(yte,(preds[algo]['te']>=thr).astype(int),zero_division=0):.1%}</b> ·
Recall <b>{recall_score(yte,(preds[algo]['te']>=thr).astype(int)):.1%}</b>
</div></div>""", unsafe_allow_html=True)
    cap("Rows are what actually happened; columns are what the model predicted. Raising the "
        "threshold flags fewer customers, which lifts precision and lowers recall.")

    section("4.3  What drives the prediction")
    f1, f2 = st.columns([1, 1])
    PRETTY = {"recency": "Days since last order", "frequency": "Orders placed",
              "monetary": "Total spend", "avg_interval_days": "Usual gap between orders",
              "recency_vs_interval": "How overdue the customer is",
              "orders_30d": "Orders in last 30 days", "orders_60d": "Orders in last 60 days",
              "orders_90d": "Orders in last 90 days", "orders_180d": "Orders in last 180 days",
              "trend_30_90": "Recent vs typical rate", "trend_90_180": "Medium-term trend",
              "avg_order_value": "Spend per order", "tenure_days": "Customer tenure",
              "late_rate": "Share of late deliveries", "pct_promo": "Discount usage",
              "pct_delivery": "Delivery preference", "pct_weekend": "Weekend preference",
              "total_margin": "Profit generated", "margin_per_order": "Profit per order",
              "cuisine_variety": "Cuisine variety", "avg_items": "Items per order",
              "avg_rating": "Average rating given", "n_restaurants": "Outlets visited",
              "has_meal_plan": "Has a meal plan", "referred_by_flag": "Joined by referral"}

    def nice(k):
        if k in PRETTY: return PRETTY[k]
        for pfx, lab_ in [("acquisition_channel_", "Acquired via "), ("home_zone_", "Lives in "),
                          ("age_band_", "Age "), ("preferred_platform_", "Uses ")]:
            if k.startswith(pfx): return lab_ + k[len(pfx):]
        return k.replace("_", " ").capitalize()

    with f1:
        imp = M["importance"].head(14).sort_values()
        fig = px.bar(x=imp.values, y=[nice(i) for i in imp.index], orientation="h",
                     color_discrete_sequence=[NAVY],
                     title=f"Feature importance — {best}")
        st.plotly_chart(theme(fig, 430, legend="none", xtitle="Relative importance", ytitle=""),
                        width="stretch")
        cap("Importance shows which fields the model relies on, but not in which direction.")
    with f2:
        coef = M["coef"]
        top = pd.concat([coef.head(7), coef.tail(7)])
        fig = px.bar(x=top.values, y=[nice(i) for i in top.index], orientation="h",
                     color=["Protective" if v < 0 else "Raises risk" for v in top.values],
                     color_discrete_map={"Protective": TEAL, "Raises risk": CORAL},
                     title="Direction of effect (logistic coefficients)")
        fig.add_vline(x=0, line_color=INK, line_width=1)
        st.plotly_chart(theme(fig, 430, xtitle="← retains customer      increases churn →",
                              ytitle=""), width="stretch")
        cap("Red raises the probability of churn; green protects against it.")

    section("4.4  Threshold behaviour")
    p_te = preds[best]["te"]
    rows = []
    for t in np.arange(.05, .96, .01):
        q = (p_te >= t).astype(int)
        if q.sum() < 8: continue
        rows.append({"Threshold": t, "Accuracy": accuracy_score(yte, q),
                     "Precision": precision_score(yte, q, zero_division=0),
                     "Recall": recall_score(yte, q)})
    sw = pd.DataFrame(rows)
    band = sw[(sw.Precision.between(.80, .88)) & (sw.Accuracy >= .80)]
    t1, t2 = st.columns([1.5, 1])
    with t1:
        fig = go.Figure()
        for col, colr in [("Accuracy", NAVY), ("Precision", TEAL), ("Recall", CORAL)]:
            fig.add_trace(go.Scatter(x=sw.Threshold, y=sw[col], name=col,
                                     line=dict(color=colr, width=2.4)))
        fig.add_hrect(y0=.80, y1=.88, fillcolor=rgba(GOLD, .12), line_width=0,
                      annotation_text="Precision target band", annotation_position="top left",
                      annotation_font=dict(size=10, color=GOLD))
        fig.add_vline(x=.50, line_dash="dot", line_color=SLATE)
        fig.update_layout(title=f"Metric trade-off across thresholds — {best}",
                          yaxis_tickformat=".0%")
        st.plotly_chart(theme(fig, 380, xtitle="Classification threshold",
                              ytitle="Score"), width="stretch")
    with t2:
        target = pd.DataFrame([
            ["Accuracy ≥ 80%", f"{met.loc[best,'Test accuracy']:.1%}",
             "Met" if met.loc[best, "Test accuracy"] >= .80 else "Not met"],
            ["Precision 80–88%",
             f"{band.Precision.iloc[0]:.1%} at threshold {band.Threshold.iloc[0]:.2f}"
             if len(band) else "Not reachable",
             "Met" if len(band) else "Not met"],
            ["AUC > 0.75", f"{met.loc[best,'AUC']:.3f}",
             "Met" if met.loc[best, "AUC"] > .75 else "Not met"],
            ["No over/underfitting", f"gap {met.loc[best,'Overfit gap']:+.3f}",
             "Met" if abs(met.loc[best, "Overfit gap"]) < .10 else "Review"],
        ], columns=["Requirement", "Achieved", "Status"])
        st.dataframe(target, hide_index=True, width="stretch")
        if len(band):
            b0 = band.iloc[0]
            cap(f"At the precision-target threshold ({b0.Threshold:.2f}) the model reaches "
                f"{b0.Precision:.0%} precision and {b0.Accuracy:.0%} accuracy, but recall falls "
                f"to {b0.Recall:.0%}. Precision and recall move in opposite directions — the "
                "Prescriptive stage prices that trade-off rather than assuming one is correct.")

    hi = int((scored.churn_probability >= .5).sum())
    insights("Predictive findings", [
        f"<b>{best} performs best</b> with {met.loc[best,'Test accuracy']:.0%} accuracy and an "
        f"AUC of {met.loc[best,'AUC']:.2f} on customers it has never seen.",
        "<b>Order recency measured against the customer's own rhythm is the strongest signal</b> "
        "— someone who normally orders weekly and has been quiet for a month is a bigger concern "
        "than a quarterly customer at the same absolute gap.",
        "<b>Nearest-neighbour scores near-perfectly on training data and poorly on new customers</b>, "
        "a clear demonstration of memorisation rather than learning.",
        f"<b>{hi:,} customers currently score above 50% churn probability.</b> The next stage "
        "decides which of them are worth contacting.",
    ])


# ============================================================================
# 6. PRESCRIPTIVE  (simple, three questions)
# ============================================================================
# --- default retention economics -------------------------------------------
ECON = dict(margin=0.30,        # contribution margin on incremental orders
            horizon=12,         # months of value credited to a save
            accept=0.30,        # share of true churners the offer wins back
            voucher=30.0,       # AED face value
            redeem=0.45,        # share of ALL contacted who redeem it
            contact=2.0)        # AED cost of reaching one customer


def campaign(scored, threshold, e, avg_orders_year, aov):
    flagged = scored[scored.churn_probability >= threshold]
    n = len(flagged)
    true_churn = int(flagged.churned.sum()) if "churned" in flagged else 0
    saves = true_churn * e["accept"]
    value_per_save = avg_orders_year * (e["horizon"] / 12) * aov * e["margin"]
    cost_per_contact = e["contact"] + e["voucher"] * e["redeem"]
    benefit = saves * value_per_save
    cost = n * cost_per_contact
    return dict(contacted=n, true_churn=true_churn, saves=saves, benefit=benefit, cost=cost,
                profit=benefit - cost, roi=(benefit / cost) if cost > 0 else 0,
                value_per_save=value_per_save, cost_per_contact=cost_per_contact)


def page_prescriptive():
    page_head("Stage 4 of 4", "Prescriptive Analysis",
              "Turning the risk scores into a decision: who to contact, what it is worth, and "
              "what the campaign is expected to return.", stage=3)

    scored = M["scored"].copy()
    avg_orders_year = float(feat_all.frequency.mean())
    aov = float(OK.order_total_aed.mean())

    ths = np.arange(.05, .96, .01)
    curve = pd.DataFrame([{"threshold": t, **campaign(scored, t, ECON, avg_orders_year, aov)}
                          for t in ths])
    curve = curve[curve.contacted >= 10]
    best = curve.loc[curve.profit.idxmax()]
    TH = float(best.threshold)

    # ---------------- the three questions ----------------
    section("5.1  The decision in three numbers")
    a, b, c = st.columns(3)
    with a:
        st.markdown(f"""<div class="kpi" style="height:100%">
<div class="kpi-l">1 · Who do we contact?</div>
<div class="kpi-v">{int(best.contacted):,}</div>
<div class="kpi-s">customers scoring above <b>{TH:.0%}</b> churn risk
&nbsp;·&nbsp; {best.contacted/len(scored):.0%} of the scored base</div></div>""",
                    unsafe_allow_html=True)
    with b:
        st.markdown(f"""<div class="kpi" style="height:100%">
<div class="kpi-l">2 · What is a save worth?</div>
<div class="kpi-v">{aed(best.value_per_save)}</div>
<div class="kpi-s">{avg_orders_year:.1f} orders/year × {aed(aov,0)} ×
{ECON['margin']:.0%} margin over {ECON['horizon']} months</div></div>""",
                    unsafe_allow_html=True)
    with c:
        st.markdown(f"""<div class="kpi" style="height:100%">
<div class="kpi-l">3 · What does it return?</div>
<div class="kpi-v">{best.roi:.1f}×</div>
<div class="kpi-s">{aed(best.profit)} net profit
&nbsp;·&nbsp; healthy retention campaigns run 3–5×</div></div>""",
                    unsafe_allow_html=True)

    note(f"Each contact costs <b>{aed(ECON['contact'],0)}</b> to send plus a "
         f"<b>{aed(ECON['voucher'],0)}</b> voucher redeemed by <b>{ECON['redeem']:.0%}</b> of "
         f"everyone contacted — including loyal customers who would have returned anyway. That "
         f"redemption by non-churners is precisely why targeting beats contacting everybody.")

    # ---------------- profit curve + policy comparison ----------------
    section("5.2  Why this cut-off")
    g1, g2 = st.columns([1.4, 1])
    with g1:
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=curve.threshold, y=curve.profit, mode="lines",
                                 name="Expected profit", line=dict(color=TEAL, width=3),
                                 fill="tozeroy", fillcolor=rgba(TEAL, .12)))
        fig.add_vline(x=TH, line_dash="dash", line_color=GOLD, line_width=2)
        fig.add_annotation(x=TH, y=float(best.profit), text=f"  Best cut-off {TH:.0%}",
                           showarrow=False, xanchor="left", font=dict(size=11, color=GOLD))
        fig.add_hline(y=0, line_color=SLATE, line_width=1)
        fig.update_layout(title="Expected campaign profit at every cut-off",
                          xaxis_tickformat=".0%")
        st.plotly_chart(theme(fig, 380, legend="none",
                              xtitle="Contact customers scoring above this risk",
                              ytitle="Expected profit (AED)"), width="stretch")
        cap("Contact too many and voucher cost overwhelms the benefit; contact too few and most "
            "leavers slip away untouched. The peak is the recommendation.")
    with g2:
        pol = []
        for nm_, t in [("Contact everyone", 0.0), ("Top half by risk", 0.50),
                       ("Recommended", TH), ("Only the most extreme", 0.85)]:
            e = campaign(scored, t, ECON, avg_orders_year, aov)
            pol.append({"Approach": nm_, "Contacted": e["contacted"],
                        "Profit": round(e["profit"]), "Return": round(e["roi"], 1)})
        pdf_ = pd.DataFrame(pol)
        fig = px.bar(pdf_, x="Profit", y="Approach", orientation="h",
                     color=["Recommended" if a_ == "Recommended" else "Alternative"
                            for a_ in pdf_.Approach],
                     color_discrete_map={"Recommended": TEAL, "Alternative": SLATE},
                     text="Contacted", title="Profit by targeting approach")
        fig.update_traces(texttemplate="%{text:,} contacted", textposition="outside",
                          cliponaxis=False)
        st.plotly_chart(theme(fig, 380, legend="none", xtitle="Expected profit (AED)",
                              ytitle=""), width="stretch")
        st.dataframe(pdf_.style.format({"Contacted": "{:,}", "Profit": "AED {:,.0f}",
                                        "Return": "{:.1f}×"}),
                     hide_index=True, width="stretch")

    # ---------------- the list ----------------
    section("5.3  Priority contact list")
    l1, l2 = st.columns([1, 3])
    with l1:
        min_val = st.slider("Minimum lifetime spend (AED)", 0,
                            int(scored.monetary.quantile(.95)), 0, 100, key="pl_val")
        topn = st.slider("Rows to display", 10, 200, 40, 10, key="pl_n")
        st.markdown("<div style='height:.4rem'></div>", unsafe_allow_html=True)
        note("Ranked by <b>money at risk</b>, not by risk alone. A 90%-risk customer who "
             "rarely spends is worth less attention than a 60%-risk regular.")
    lst = scored[scored.churn_probability >= TH].copy()
    lst = lst.merge(M["segments"][["customer_id", "segment"]], on="customer_id", how="left")
    lst = lst[lst.monetary >= min_val]
    lst["value_at_risk"] = (lst.churn_probability * lst.frequency * aov * ECON["margin"]).round(0)
    lst = lst.nlargest(topn, "value_at_risk")
    with l2:
        show = lst[["customer_id", "segment", "churn_probability", "recency", "frequency",
                    "monetary", "value_at_risk", "acquisition_channel"]].copy()
        show.columns = ["Customer", "Segment", "Churn risk", "Days since last order",
                        "Orders", "Lifetime spend", "Margin at risk", "Acquired via"]
        st.dataframe(show.style.format({"Churn risk": "{:.0%}", "Lifetime spend": "AED {:,.0f}",
                                        "Margin at risk": "AED {:,.0f}"})
                     .background_gradient(subset=["Churn risk"], cmap="Reds"),
                     hide_index=True, width="stretch", height=360)
        st.download_button("Download contact list (CSV)", show.to_csv(index=False),
                           "retention_contact_list.csv", "text/csv")

    # ---------------- other levers ----------------
    section("5.4  Menu and bundle actions")
    item = OI.groupby("item_name").agg(units=("quantity", "sum"),
                                       revenue=("line_amount_aed", "sum"),
                                       margin=("line_margin", "sum")).reset_index()
    item["margin_per_unit"] = item.margin / item.units
    pc, mc = item.units.median(), item.margin_per_unit.median()
    n1, n2 = st.columns(2)
    with n1:
        st.markdown("**Menu changes**")
        t1_, t2_ = st.tabs(["Remove or re-cost", "Promote"])
        with t1_:
            d_ = item[(item.units < pc) & (item.margin_per_unit < mc)].nsmallest(8, "margin")
            d_ = d_[["item_name", "units", "margin"]].round(0)
            d_.columns = ["Dish", "Plates sold", "Total contribution (AED)"]
            st.dataframe(d_, hide_index=True, width="stretch")
            st.caption("Low volume and low contribution. Removing these shortens preparation "
                       "time, which Section 2.1 showed matters at peak hours.")
        with t2_:
            g_ = item[(item.units < pc) & (item.margin_per_unit >= mc)].nlargest(8, "margin_per_unit")
            g_ = g_[["item_name", "units", "margin_per_unit"]].round(1)
            g_.columns = ["Dish", "Plates sold", "Contribution per plate (AED)"]
            st.dataframe(g_, hide_index=True, width="stretch")
            st.caption("Strong margin, weak volume. Menu placement and a server prompt cost "
                       "nothing to trial.")
    with n2:
        st.markdown("**Bundles supported by the data**")
        rules = mine_rules(OI, O)
        if len(rules):
            top = rules.nlargest(8, "lift")[["antecedent", "consequent", "confidence", "lift"]]
            top.columns = ["When they order", "They usually add", "How often", "Lift"]
            st.dataframe(top.style.format({"How often": "{:.0%}", "Lift": "{:.2f}×"}),
                         hide_index=True, width="stretch")
            st.caption("Lift above 1 means the pairing beats chance. These are the safest "
                       "combinations to price as a set.")
        else:
            st.info("No associations clear the thresholds under the current filters.")

    insights("Prescriptive findings", [
        f"<b>Contact the {int(best.contacted):,} customers scoring above {TH:.0%}</b>, working "
        f"top-down by margin at risk. Expected return {best.roi:.1f}× on "
        f"{aed(best.cost)} of campaign spend.",
        f"<b>Contacting everyone destroys value.</b> It costs "
        f"{aed(campaign(scored,0.0,ECON,avg_orders_year,aov)['cost'])} and returns "
        f"{campaign(scored,0.0,ECON,avg_orders_year,aov)['roi']:.1f}×, because loyal customers "
        "redeem the voucher too.",
        "<b>Rank by money at risk, not probability.</b> The two lists differ, and the second "
        "spends budget on customers who were never worth much.",
        "<b>Retention is not only vouchers.</b> Section 2.1 showed a courier failure caused a "
        "measurable ratings collapse — service fixes prevent churn that no discount repairs.",
    ])
    insights("Test these assumptions before committing", [
        f"<b>Acceptance rate ({ECON['accept']:.0%})</b> is the single most sensitive input. "
        "If the offer only wins back half as many customers, the campaign roughly halves in value.",
        f"<b>Voucher redemption ({ECON['redeem']:.0%})</b> drives cost. A more generous or more "
        "widely redeemed offer can push the campaign below break-even.",
        f"<b>Value horizon ({ECON['horizon']} months)</b> assumes a saved customer keeps ordering "
        "for a year. Shorten it and the case weakens quickly.",
        "Use the <b>What-If Simulator</b> to move each of these and watch the recommended "
        "cut-off and return respond.",
    ], kind="act")


# ============================================================================
# 7. WHAT-IF SIMULATOR
# ============================================================================
def page_whatif():
    page_head("Decision support", "What-If Simulator",
              "Every figure in the Prescriptive stage rests on assumptions. Change them here "
              "and watch the recommendation move. A conclusion that survives pessimistic "
              "settings is safe to act on.")

    scored = M["scored"].copy()
    avg_orders_year = float(feat_all.frequency.mean())
    aov_default = float(OK.order_total_aed.mean())
    t1, t2, t3 = st.tabs(["Retention campaign", "Individual customer", "Service improvement"])

    # ---------------- campaign ----------------
    with t1:
        section("Assumptions")
        a, b, c = st.columns(3)
        with a:
            voucher = st.slider("Voucher value (AED)", 0, 120, int(ECON["voucher"]), 5, key="w_v")
            redeem = st.slider("Share of contacted who redeem", 0.0, 1.0, ECON["redeem"], .05,
                               key="w_r", help="Includes loyal customers who would have returned")
        with b:
            accept = st.slider("Share of true churners won back", 0.0, .80, ECON["accept"], .05,
                               key="w_a")
            contact = st.slider("Cost to contact one customer (AED)", 0, 25,
                                int(ECON["contact"]), 1, key="w_c")
        with c:
            horizon = st.slider("Months of value credited to a save", 1, 24, ECON["horizon"], 1,
                                key="w_h")
            margin = st.slider("Contribution margin", .05, .60, ECON["margin"], .01,
                               key="w_m", format="%.0f%%")
        e = dict(margin=margin, horizon=horizon, accept=accept, voucher=voucher,
                 redeem=redeem, contact=contact)

        ths = np.arange(.05, .96, .01)
        curve = pd.DataFrame([{"threshold": t, **campaign(scored, t, e, avg_orders_year,
                                                          aov_default)} for t in ths])
        curve = curve[curve.contacted >= 10]
        viable = len(curve) and curve.profit.max() > 0
        best = curve.loc[curve.profit.idxmax()] if viable else None

        section("Outcome")
        if not viable:
            st.error("**No campaign is worth running under these assumptions.** The offer costs "
                     "more than the customers it wins back are worth. Reduce the voucher value, "
                     "improve the acceptance rate, or extend the value horizon.")
        k = st.columns(5)
        vals = ([f"{best.threshold:.0%}", f"{int(best.contacted):,}", f"{best.saves:.0f}",
                 aed(best.profit), f"{best.roi:.1f}×"] if viable else ["—", "0", "0", "AED 0", "—"])
        for col, lab_, val, sub in zip(
                k, ["Recommended cut-off", "Customers contacted", "Customers retained",
                    "Net profit", "Return on spend"], vals,
                ["risk score threshold", "from the scored base", "expected saves",
                 "after all costs", "3–5× is a healthy campaign"]):
            with col: kpi(lab_, val, sub)

        g1, g2 = st.columns([1.4, 1])
        with g1:
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=curve.threshold, y=curve.profit, mode="lines",
                                     line=dict(color=TEAL, width=3), fill="tozeroy",
                                     fillcolor=rgba(TEAL, .12), name="Expected profit"))
            fig.add_hline(y=0, line_color=SLATE)
            if viable:
                fig.add_vline(x=float(best.threshold), line_dash="dash", line_color=GOLD)
            fig.update_layout(title="Profit at every cut-off, under your assumptions",
                              xaxis_tickformat=".0%")
            st.plotly_chart(theme(fig, 370, legend="none",
                                  xtitle="Contact customers scoring above this risk",
                                  ytitle="Expected profit (AED)"), width="stretch")
        with g2:
            if viable:
                wf = go.Figure(go.Waterfall(
                    orientation="v", measure=["relative", "relative", "relative", "total"],
                    x=["Value of<br>retained customers", "Voucher cost", "Contact cost",
                       "Net profit"],
                    y=[best.benefit, -(best.contacted * voucher * redeem),
                       -(best.contacted * contact), None],
                    connector=dict(line=dict(color=MIST)),
                    increasing=dict(marker=dict(color=TEAL)),
                    decreasing=dict(marker=dict(color=CORAL)),
                    totals=dict(marker=dict(color=NAVY))))
                wf.update_layout(title="Where the money goes")
                st.plotly_chart(theme(wf, 370, legend="none", ytitle="AED", xtitle=""),
                                width="stretch")
            else:
                st.info("Adjust the assumptions until a campaign becomes profitable.")

        section("Sensitivity")
        var = st.selectbox("Vary one assumption, hold the rest",
                           ["Voucher value", "Share who redeem", "Share won back",
                            "Months of value"], key="w_sens")
        grid = {"Voucher value": np.arange(0, 121, 10),
                "Share who redeem": np.arange(.1, 1.01, .1),
                "Share won back": np.arange(.05, .81, .05),
                "Months of value": np.arange(1, 25, 2)}[var]
        keymap = {"Voucher value": "voucher", "Share who redeem": "redeem",
                  "Share won back": "accept", "Months of value": "horizon"}
        rows = []
        for gv in grid:
            ee = dict(e); ee[keymap[var]] = gv
            cc = pd.DataFrame([{"threshold": t, **campaign(scored, t, ee, avg_orders_year,
                                                           aov_default)}
                               for t in np.arange(.2, .9, .05)])
            rows.append({var: gv, "Best profit": cc.profit.max(),
                         "Return": cc.loc[cc.profit.idxmax(), "roi"]})
        sdf = pd.DataFrame(rows)
        s1, s2 = st.columns(2)
        with s1:
            fig = px.line(sdf, x=var, y="Best profit", markers=True,
                          color_discrete_sequence=[NAVY],
                          title=f"Best achievable profit as {var.lower()} changes")
            fig.add_hline(y=0, line_dash="dot", line_color=CORAL)
            st.plotly_chart(theme(fig, 330, legend="none", xtitle=var,
                                  ytitle="Best profit (AED)"), width="stretch")
        with s2:
            fig = px.line(sdf, x=var, y="Return", markers=True,
                          color_discrete_sequence=[TEAL],
                          title=f"Return on spend as {var.lower()} changes")
            fig.add_hrect(y0=3, y1=5, fillcolor=rgba(TEAL, .10), line_width=0,
                          annotation_text="Healthy range", annotation_position="top left",
                          annotation_font=dict(size=10, color=TEAL))
            fig.add_hline(y=1, line_dash="dot", line_color=CORAL)
            st.plotly_chart(theme(fig, 330, legend="none", xtitle=var,
                                  ytitle="Return (×)"), width="stretch")
        be = sdf[sdf["Best profit"] <= 0]
        if len(be):
            note(f"<b>Break-even point:</b> the campaign stops paying once {var.lower()} reaches "
                 f"<b>{be.iloc[0][var]:.2f}</b>. Keep the real-world value comfortably on the "
                 "profitable side of that.")
        else:
            note("The campaign remains profitable across this entire range — a robust conclusion.")

    # ---------------- individual ----------------
    with t2:
        section("Score a customer profile")
        note("Describe a customer and the trained model scores them live. Useful for sanity-"
             "checking the model against people the team actually knows.")
        base = M["X_template"].copy()
        med = M["scored"]
        i1, i2, i3 = st.columns(3)
        with i1:
            v_rec = st.slider("Days since last order", 0, 300, 45, 5, key="i_rec")
            v_freq = st.slider("Orders placed so far", 2, 60, 8, 1, key="i_freq")
        with i2:
            v_aov = st.slider("Average spend per order (AED)", 30, 400, 125, 5, key="i_aov")
            v_int = st.slider("Usual gap between orders (days)", 3, 180, 30, 1, key="i_int")
        with i3:
            v_late = st.slider("Share of orders arriving late", 0.0, 1.0, .2, .05, key="i_late")
            v_promo = st.slider("Discount usage", 0.0, 1.0, .3, .05, key="i_promo")

        for col, val in [("recency", v_rec), ("frequency", v_freq), ("avg_order_value", v_aov),
                         ("avg_interval_days", v_int), ("late_rate", v_late),
                         ("pct_promo", v_promo)]:
            if col in base.columns: base[col] = val
        if "monetary" in base: base["monetary"] = v_aov * v_freq
        if "recency_vs_interval" in base: base["recency_vs_interval"] = v_rec / max(v_int, 1)
        if "tenure_days" in base: base["tenure_days"] = v_int * v_freq
        for d_, span in [("orders_30d", 30), ("orders_60d", 60), ("orders_90d", 90),
                         ("orders_180d", 180)]:
            if d_ in base:
                base[d_] = 0 if v_rec > span else max(0, int(span / max(v_int, 1)))
        if "trend_30_90" in base:
            base["trend_30_90"] = (base["orders_30d"].iloc[0] /
                                   max(base["orders_90d"].iloc[0] / 3, .01))

        prob = float(M["fitted"][M["best"]].predict_proba(base)[:, 1][0])
        band = ("Low" if prob < .35 else "Medium" if prob < .55
                else "High" if prob < .75 else "Critical")
        g1, g2 = st.columns([1, 1.15])
        with g1:
            fig = go.Figure(go.Indicator(
                mode="gauge+number", value=prob * 100,
                number=dict(suffix="%", font=dict(size=42, family="IBM Plex Mono")),
                title=dict(text=f"Probability of not returning<br>"
                                f"<span style='font-size:.75em;color:{SLATE}'>{band} risk</span>",
                           font=dict(size=15)),
                gauge=dict(axis=dict(range=[0, 100], ticksuffix="%"),
                           bar=dict(color=RISK_COLOR[band], thickness=.72),
                           steps=[dict(range=[0, 35], color="#E8F3F1"),
                                  dict(range=[35, 55], color="#F1F4E7"),
                                  dict(range=[55, 75], color="#FBF0E0"),
                                  dict(range=[75, 100], color="#F8E6E9")],
                           threshold=dict(line=dict(color=INK, width=3), value=prob * 100))))
            st.plotly_chart(theme(fig, 350, legend="none"), width="stretch")
        with g2:
            cmpv = pd.DataFrame({
                "Measure": ["Days since last order", "Orders placed", "Spend per order",
                            "Usual gap (days)"],
                "This customer": [v_rec, v_freq, v_aov, v_int],
                "Typical customer": [med.recency.median(), med.frequency.median(),
                                     round(med.avg_order_value.median()),
                                     round(med.avg_interval_days.median())]})
            fig = px.bar(cmpv.melt(id_vars="Measure", var_name="Who", value_name="Value"),
                         x="Value", y="Measure", color="Who", barmode="group",
                         color_discrete_map={"This customer": GOLD, "Typical customer": SLATE},
                         title="Profile against the typical customer")
            fig.update_layout(xaxis_type="log")
            st.plotly_chart(theme(fig, 350, xtitle="Value (log scale)", ytitle=""),
                            width="stretch")
            over = v_rec / max(v_int, 1)
            note(f"This customer is <b>{over:.1f}×</b> their own usual gap since ordering. "
                 "Anything beyond 1.5× is where the model starts to worry, and it is a better "
                 "trigger than a fixed number of days.")

    # ---------------- service ----------------
    with t3:
        section("Value of improving delivery reliability")
        note("Section 2.1 showed that late deliveries damage ratings and precede churn. This "
             "estimates what a reliability improvement is worth, using the relationship between "
             "lateness and churn that is present in the data.")
        dl = OK[(OK.order_channel == "delivery") & OK.total_min.notna()]
        cur = float(dl.is_late.mean()) if len(dl) else 0.0
        if cur <= 0:
            st.info("Include the Delivery channel to use this simulator."); return
        s1, s2 = st.columns(2)
        with s1:
            target = st.slider("Target share of late deliveries", 0.0, float(cur),
                               float(max(cur * .5, .01)), .01, format="%.0f%%", key="s_t")
            fix_cost = st.slider("Annual cost of the fix (AED)", 0, 300000, 60000, 10000,
                                 key="s_c")
        lab = M["scored"]
        slope = float(np.polyfit(lab.late_rate.fillna(0), lab.churned, 1)[0])
        drop = max(slope * (cur - target), 0)
        retained = drop * len(lab)
        value = retained * avg_orders_year * aov_default * ECON["margin"]
        with s2:
            kpi("Customers retained", f"{retained:.0f}",
                f"from a {(cur-target)*100:.0f} point reduction in late orders")
            st.markdown("<div style='height:.5rem'></div>", unsafe_allow_html=True)
            kpi("Annual value", aed(value), f"net {aed(value-fix_cost)} after the fix")
        f1, f2 = st.columns(2)
        with f1:
            bins = pd.cut(lab.late_rate.fillna(0), [-.01, .1, .25, .5, 1.01],
                          labels=["Under 10%", "10–25%", "25–50%", "Over 50%"])
            cb = lab.groupby(bins, observed=True).churned.mean().reset_index()
            cb.columns = ["Share of orders late", "Churn rate"]
            fig = px.bar(cb, x="Share of orders late", y="Churn rate", text_auto=".0%",
                         color="Churn rate", color_continuous_scale=[SKY, CORAL],
                         title="Churn rate against delivery reliability")
            fig.update_layout(yaxis_tickformat=".0%", coloraxis_showscale=False)
            st.plotly_chart(theme(fig, 340, legend="none",
                                  xtitle="Share of the customer's orders that arrived late",
                                  ytitle="Share who stopped ordering"), width="stretch")
            cap("An observed relationship rather than proof of cause — but Section 2.1 "
                "establishes the mechanism.")
        with f2:
            xs = np.linspace(0, cur, 25)
            ys = [max(slope * (cur - x), 0) * len(lab) * avg_orders_year * aov_default
                  * ECON["margin"] for x in xs]
            fig = go.Figure(go.Scatter(x=xs, y=ys, mode="lines",
                                       line=dict(color=TEAL, width=3), fill="tozeroy",
                                       fillcolor=rgba(TEAL, .12)))
            fig.add_hline(y=fix_cost, line_dash="dash", line_color=CORAL)
            fig.add_annotation(x=cur * .55, y=fix_cost, text="Cost of the fix", showarrow=False,
                               yshift=12, font=dict(size=10, color=CORAL))
            fig.add_vline(x=target, line_dash="dot", line_color=GOLD)
            fig.update_layout(title="Value of improved reliability", xaxis_tickformat=".0%")
            fig.update_xaxes(autorange="reversed")
            st.plotly_chart(theme(fig, 340, legend="none",
                                  xtitle="Share of orders arriving late (improving →)",
                                  ytitle="Annual value (AED)"), width="stretch")
            cap("Read right to left. Where the green area rises above the red line, the fix "
                "pays for itself.")

    insights("Using this page", [
        "<b>Start with your worst case.</b> If the recommendation still holds under pessimistic "
        "assumptions, it can be acted on with confidence.",
        "<b>Watch the break-even markers.</b> They identify the single assumption the plan "
        "depends on most — that is the number worth measuring properly in a pilot.",
        "<b>The individual scorer is a sanity check</b>, not evidence about a specific person. "
        "The model ranks well; it does not know the future.",
    ])


# ============================================================================
# ROUTER
# ============================================================================
ROUTES = {
    "Data Overview": page_overview,
    "Descriptive Analysis": page_descriptive,
    "Diagnostic Analysis": page_diagnostic,
    "Customer Segmentation": page_segments,
    "Predictive Analysis": page_predictive,
    "Prescriptive Analysis": page_prescriptive,
    "What-If Simulator": page_whatif,
}
ROUTES[page]()

st.markdown(f"<hr><div style='color:{SLATE};font-size:.76rem;text-align:center;padding:.4rem 0'>"
            f"Saffron Group · Restaurant Analytics · {len(orders):,} orders · "
            f"{orders.placed_at.min():%b %Y} – {orders.placed_at.max():%b %Y}</div>",
            unsafe_allow_html=True)
