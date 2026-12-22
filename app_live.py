"""
Saffron Group — Live Operations & Executive Alerts
Streams from Postgres (see docker-compose.yml + streaming/producer.py).

Run:
    docker compose up -d
    python streaming/seed_from_csv.py      # once
    python streaming/producer.py           # in its own terminal, keep running
    streamlit run app_live.py
"""
import os
import sys
from datetime import timedelta

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from sqlalchemy import text

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from streaming.db import get_engine
from streaming import alerts, incident_ctl, stream_ctl
from theme import (INK, NAVY, SKY, GOLD, TEAL, CORAL, AMBER, SLATE, MIST,
                   PAPER, SURFACE, RISK_COLOR, RISK_TEXT, CHANNEL_LABEL, STATUS_LABEL, aed, rgba)

# ============================================================================
# DESIGN SYSTEM — colors live in theme.py (shared with app.py); Title-Case
# keyed maps here since this file's charts group by the display label.
# ============================================================================
CHANNEL_COLOR = {"Dine In": NAVY, "Pickup": TEAL, "Delivery": GOLD}
STATUS_COLOR = {"Completed": TEAL, "Cancelled": CORAL, "Refunded": AMBER}
REST_COLOR_SEQ = [NAVY, CORAL, TEAL, GOLD]

st.set_page_config(page_title="Saffron Group — Live Ops", page_icon="◉",
                   layout="wide", initial_sidebar_state="expanded")

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:wght@600;700&family=Inter:wght@400;500;600;700&family=IBM+Plex+Mono:wght@500;600&display=swap');
html, body, .stApp {{ background:{PAPER}; }}
.stApp, p, li, label, div, span {{ font-family:'Inter',system-ui,sans-serif; color:{INK}; }}
h1,h2,h3,h4 {{ font-family:'Source Serif 4',Georgia,serif !important; color:{INK} !important; }}
.page-title {{ font-family:'Source Serif 4',Georgia,serif; font-size:1.9rem; font-weight:700; margin:0 0 .1rem 0; }}
.page-sub {{ font-size:.92rem; color:{SLATE}; margin-bottom:1rem; }}
.livepill {{ display:inline-block; padding:.15rem .55rem; border-radius:20px; font-size:.72rem;
    font-weight:700; letter-spacing:.06em; text-transform:uppercase; }}
.pill-on {{ background:#E4F3EF; color:{TEAL}; }}
.pill-off {{ background:#F5E4E7; color:{CORAL}; }}
.kpi {{ background:{SURFACE}; border:1px solid {MIST}; border-radius:8px; padding:.85rem 1rem; height:100%; }}
.kpi-l {{ font-size:.66rem; font-weight:700; letter-spacing:.09em; text-transform:uppercase; color:{SLATE}; margin-bottom:.3rem; }}
.kpi-v {{ font-family:'IBM Plex Mono',monospace; font-size:1.45rem; font-weight:600; }}
.kpi-s {{ font-size:.72rem; color:{SLATE}; margin-top:.2rem; }}
.sec {{ font-family:'Source Serif 4',Georgia,serif; font-size:1.1rem; font-weight:700;
    margin:1.4rem 0 .5rem 0; padding-bottom:.3rem; border-bottom:2px solid {MIST}; }}
.risk-card {{ background:{SURFACE}; border:1px solid {MIST}; border-left:5px solid var(--c);
    border-radius:8px; padding:.75rem .95rem; margin-bottom:.55rem; }}
.risk-top {{ display:flex; justify-content:space-between; align-items:baseline; }}
.risk-name {{ font-weight:600; font-size:.88rem; }}
.risk-badge {{ font-size:.68rem; font-weight:700; text-transform:uppercase; letter-spacing:.06em;
    color:var(--t); }}
.risk-bar-bg {{ background:{MIST}; border-radius:4px; height:6px; margin-top:.4rem; }}
.risk-bar-fg {{ background:var(--c); border-radius:4px; height:6px; }}
.overall {{ background:{SURFACE}; border:1px solid {MIST}; border-radius:10px; padding:1.1rem 1.3rem;
    display:flex; align-items:center; gap:1.2rem; }}
.overall-num {{ font-family:'IBM Plex Mono',monospace; font-size:2.4rem; font-weight:700; color:var(--t); }}
.overall-lvl {{ font-size:1.0rem; font-weight:700; color:var(--t); text-transform:uppercase; letter-spacing:.05em; }}
.incident {{ background:#FBF1E7; border:1px solid #EAD3B0; border-left:4px solid {AMBER};
    border-radius:6px; padding:.6rem .9rem; margin-bottom:.5rem; font-size:.85rem; }}
section[data-testid="stSidebar"] {{ background:{SURFACE}; border-right:1px solid {MIST}; }}
.stTabs [data-baseweb="tab"] {{ font-weight:600; font-size:.88rem; }}
#MainMenu, footer {{ visibility:hidden; }}
</style>
""", unsafe_allow_html=True)


def kpi(label, value, sub=""):
    st.markdown(f'<div class="kpi"><div class="kpi-l">{label}</div>'
               f'<div class="kpi-v">{value}</div><div class="kpi-s">{sub}</div></div>',
               unsafe_allow_html=True)


def theme(fig, height=340):
    fig.update_layout(height=height, margin=dict(l=10, r=10, t=30, b=10),
                      paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
                      font=dict(family="Inter", color=INK, size=12),
                      legend=dict(orientation="h", y=-.2))
    fig.update_xaxes(gridcolor=MIST, zeroline=False)
    fig.update_yaxes(gridcolor=MIST, zeroline=False)
    return fig


# ============================================================================
# DB
# ============================================================================
@st.cache_resource
def engine():
    return get_engine()


def db_ok():
    try:
        with engine().begin() as cx:
            cx.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


@st.cache_data(ttl=4)
def q_window(hours, restaurants=None):
    where = "o.source='live' AND o.placed_at >= :since"
    params = {"since": pd.Timestamp.now() - timedelta(hours=hours)}
    df = pd.read_sql(text(f"""
        SELECT o.order_id, o.customer_id, o.restaurant_id, r.restaurant_name, o.order_channel,
               o.placed_at, o.prep_completed_at, o.delivered_at, o.item_count, o.subtotal_aed,
               o.discount_aed, o.delivery_fee_aed, o.order_total_aed, o.distance_km,
               o.order_status, o.rating_food, o.rating_delivery
        FROM orders o JOIN restaurants r ON r.restaurant_id = o.restaurant_id
        WHERE {where} ORDER BY o.placed_at
    """), engine(), params=params)
    if len(df):
        df["placed_at"] = pd.to_datetime(df.placed_at)
    return df


@st.cache_data(ttl=4)
def q_alerts(lookback_minutes):
    return alerts.evaluate(engine(), lookback_minutes)


@st.cache_data(ttl=10)
def q_risk_history(minutes=60):
    return alerts.history(engine(), minutes)


@st.cache_data(ttl=30)
def q_restaurants():
    return pd.read_sql("SELECT * FROM restaurants", engine())


@st.cache_data(ttl=4)
def q_paused():
    return stream_ctl.is_paused(engine())


# ============================================================================
# SIDEBAR
# ============================================================================
with st.sidebar:
    st.markdown(f"<h3 style='margin:0'>◉ Saffron Group</h3>"
               f"<div style='color:{SLATE};font-size:.78rem;margin-bottom:.9rem'>Live Operations</div>",
               unsafe_allow_html=True)
    connected = db_ok()
    st.markdown('<span class="livepill pill-on">Connected</span>' if connected
               else '<span class="livepill pill-off">Disconnected</span>', unsafe_allow_html=True)
    if not connected:
        st.error("Can't reach Postgres. Run `docker compose up -d`, then "
                "`python streaming/seed_from_csv.py` once.")
        st.stop()

    rest = q_restaurants()
    REST_NAME = dict(zip(rest.restaurant_id, rest.restaurant_name))

    st.markdown("---")
    if "streaming_on" not in st.session_state:
        # Seed session_state from the DB once per session; from here on the
        # widget itself owns "streaming_on" and we only ever push *out* to
        # the DB on an actual click (on_change), never re-derive it from
        # `value=` on every rerun — that fights Streamlit's own widget-state
        # persistence across the auto-refresh reruns and flaps the toggle.
        st.session_state["streaming_on"] = not q_paused()

    def _on_stream_toggle():
        stream_ctl.set_paused(engine(), not st.session_state["streaming_on"])
        st.cache_data.clear()

    st.toggle("Order streaming", key="streaming_on", on_change=_on_stream_toggle,
             help="Pause to stop the streamer from generating new live orders. "
                 "Toggle back on to resume — the streamer checks this every tick.")
    paused_now = not st.session_state["streaming_on"]
    st.markdown('<span class="livepill pill-off">Paused</span>' if paused_now
               else '<span class="livepill pill-on">Streaming</span>', unsafe_allow_html=True)

    st.markdown("---")
    auto = st.toggle("Auto-refresh", value=True)
    refresh_sec = st.slider("Refresh every (sec)", 3, 30, 5)
    lookback = st.slider("Alert lookback window (min)", 10, 60, 20, step=5)
    trend_hours = st.slider("Trend window (hours)", 1, 12, 3)

    if auto:
        try:
            from streamlit_autorefresh import st_autorefresh
            st_autorefresh(interval=refresh_sec * 1000, key="live_tick")
        except ImportError:
            st.caption("Install `streamlit-autorefresh` (see requirements-live.txt) for auto-refresh.")

    st.markdown("---")
    with st.expander("Demo controls: trigger an incident"):
        st.caption("Inserts an incident the streamer picks up on its next tick "
                  "(within a few seconds) and applies to real order generation — "
                  "not just a UI flag.")
        inc_kind = st.selectbox("Kind", incident_ctl.KINDS,
                                format_func=lambda k: incident_ctl.KIND_LABEL[k])
        inc_rest = st.selectbox("Restaurant", rest.restaurant_id,
                                format_func=lambda r: REST_NAME.get(r, r))
        if st.button("Trigger incident", width="stretch"):
            inc = incident_ctl.trigger(engine(), inc_rest, REST_NAME.get(inc_rest, inc_rest), kind=inc_kind)
            st.success(f"Triggered: {inc['description']}")
            st.cache_data.clear()

    st.markdown("---")
    st.caption(f"Now: {pd.Timestamp.now():%d %b %Y, %H:%M:%S}")
    if st.button("Refresh now"):
        st.cache_data.clear()
        st.rerun()

st.markdown('<div class="page-title">Live Operations & Executive Alerts</div>'
           '<div class="page-sub">Real-time order stream from the Postgres live feed, with a '
           'fuzzy-logic risk index watching for service degradation as it happens.</div>',
           unsafe_allow_html=True)

tab_exec, tab_ops = st.tabs(["Executive", "Live Operations"])

# ============================================================================
# EXECUTIVE TAB
# ============================================================================
with tab_exec:
    if paused_now:
        st.warning("Order streaming is paused — no new live orders are being generated. "
                  "Toggle **Order streaming** on in the sidebar to resume.")

    A = q_alerts(lookback)
    W = q_window(max(trend_hours, lookback / 60))

    if A["n_recent"] == 0:
        st.warning("No live orders yet. Start the streamer: `python streaming/producer.py`. "
                  "This page updates automatically once orders start arriving.")
    elif A["low_data"]:
        st.info(f"Only {A['n_recent']} live order(s) in the last {lookback} min — risk scores will "
               "stabilize as more orders stream in.")

    c1, c2 = st.columns([1, 2])
    with c1:
        col, txt = RISK_COLOR[A["overall_level"]], RISK_TEXT[A["overall_level"]]
        base = A["baseline_expected"]
        base_s = f"{base:.1f}" if base < 2 else f"{base:.0f}"
        st.markdown(f'<div class="overall" style="--c:{col};--t:{txt}">'
                   f'<div class="overall-num">{A["overall_score"]:.0f}</div>'
                   f'<div><div class="overall-lvl">{A["overall_level"]} risk</div>'
                   f'<div class="kpi-s">Executive risk index · last {lookback} min · '
                   f'{A["n_recent"]} orders vs ~{base_s} typical for this hour</div></div></div>',
                   unsafe_allow_html=True)
    with c2:
        cc = st.columns(4)
        recent_ok = A["n_recent"] > 0
        rev = W[W.order_status == "completed"].order_total_aed.sum() if len(W) else 0
        aov = W[W.order_status == "completed"].order_total_aed.mean() if len(W) else 0
        comp_rate = (W.order_status == "completed").mean() if len(W) else 0
        with cc[0]:
            kpi("Live orders", f"{A['n_recent']}", f"last {lookback} min")
        with cc[1]:
            kpi("Revenue", aed(rev), f"trailing {trend_hours}h")
        with cc[2]:
            kpi("Avg order value", aed(aov, 0) if aov == aov else "—", f"trailing {trend_hours}h")
        with cc[3]:
            kpi("Completion rate", f"{comp_rate:.0%}" if comp_rate == comp_rate else "—",
               f"trailing {trend_hours}h")

    if A["incidents"]:
        st.markdown('<div class="sec">Active incidents</div>', unsafe_allow_html=True)
        for inc in A["incidents"]:
            remain = max(0, int((inc["ends_at"] - pd.Timestamp.now()).total_seconds() // 60))
            st.markdown(f'<div class="incident">⚠ <b>{REST_NAME.get(inc["restaurant_id"], inc["restaurant_id"])}</b>'
                       f' — {inc["description"]} <i>(~{remain} min remaining)</i></div>',
                       unsafe_allow_html=True)

    st.markdown('<div class="sec">Risk breakdown</div>', unsafe_allow_html=True)
    rc1, rc2 = st.columns(2)
    for i, card in enumerate(A["cards"]):
        col, txt = RISK_COLOR[card["level"]], RISK_TEXT[card["level"]]
        target = rc1 if i % 2 == 0 else rc2
        with target:
            st.markdown(f'''<div class="risk-card" style="--c:{col};--t:{txt}">
                <div class="risk-top"><span class="risk-name">{card["label"]}</span>
                <span class="risk-badge">{card["level"]} · {card["score"]:.0f}</span></div>
                <div class="risk-bar-bg"><div class="risk-bar-fg" style="width:{card["score"]:.0f}%"></div></div>
                </div>''', unsafe_allow_html=True)

    st.markdown('<div class="sec">Risk index (trailing hour)</div>', unsafe_allow_html=True)
    RH = q_risk_history(60)
    if len(RH) >= 2:
        fig = go.Figure()
        bands = [(0, 25, "Low"), (25, 50, "Medium"), (50, 75, "High"), (75, 100, "Critical")]
        for lo, hi, lvl in bands:
            fig.add_hrect(y0=lo, y1=hi, fillcolor=rgba(RISK_COLOR[lvl], .10), line_width=0)
        fig.add_scatter(x=RH.ts, y=RH.overall_score, mode="lines", line=dict(color=INK, width=2),
                        name="Risk index")
        fig.update_yaxes(range=[0, 100], title="Risk score")
        theme(fig, 220)
        fig.update_layout(showlegend=False)
        st.plotly_chart(fig, width="stretch")
    else:
        st.caption("Risk history builds up as the streamer runs — check back in a minute.")

    st.markdown('<div class="sec">Order flow (right now)</div>', unsafe_allow_html=True)
    if len(W):
        bucket = W.set_index("placed_at").resample("1min").agg(
            orders=("order_id", "count"), revenue=("order_total_aed", "sum")).reset_index()
        fig = go.Figure()
        fig.add_bar(x=bucket.placed_at, y=bucket.orders, name="Orders/min", marker_color=NAVY)
        theme(fig, 260)
        fig.update_layout(showlegend=False, title="Orders per minute")
        st.plotly_chart(fig, width="stretch")
    else:
        st.caption("Waiting for live orders to chart…")

# ============================================================================
# LIVE OPERATIONS TAB
# ============================================================================
with tab_ops:
    W = q_window(trend_hours)
    if len(W) == 0:
        st.warning("No live orders in this window yet. Start `python streaming/producer.py` "
                  "and widen the trend window if needed.")
        st.stop()

    st.markdown('<div class="sec">Revenue & order trend</div>', unsafe_allow_html=True)
    freq = "1min" if trend_hours <= 2 else "5min"
    bucket = W.set_index("placed_at").resample(freq).agg(
        orders=("order_id", "count"), revenue=("order_total_aed", "sum")).reset_index()
    fig = go.Figure()
    fig.add_bar(x=bucket.placed_at, y=bucket.orders, name="Orders", marker_color=SKY, yaxis="y1")
    fig.add_scatter(x=bucket.placed_at, y=bucket.revenue, name="Revenue (AED)", mode="lines+markers",
                    line=dict(color=GOLD, width=2), yaxis="y2")
    fig.update_layout(yaxis=dict(title="Orders"), yaxis2=dict(title="AED", overlaying="y", side="right"))
    theme(fig, 320)
    st.plotly_chart(fig, width="stretch")

    cA, cB = st.columns(2)
    with cA:
        st.markdown('<div class="sec">Channel mix</div>', unsafe_allow_html=True)
        cm = W.order_channel.map(CHANNEL_LABEL).value_counts().reset_index()
        cm.columns = ["Channel", "n"]
        fig = px.pie(cm, names="Channel", values="n", hole=.55,
                    color="Channel", color_discrete_map=CHANNEL_COLOR)
        fig.update_traces(textinfo="percent", textfont_size=13)
        theme(fig, 280)
        st.plotly_chart(fig, width="stretch")
    with cB:
        st.markdown('<div class="sec">Order status</div>', unsafe_allow_html=True)
        sm = W.order_status.map(STATUS_LABEL).value_counts().reset_index()
        sm.columns = ["Status", "Orders"]
        fig = px.bar(sm, x="Status", y="Orders", color="Status", color_discrete_map=STATUS_COLOR)
        fig.update_layout(showlegend=False)
        theme(fig, 280)
        st.plotly_chart(fig, width="stretch")

    st.markdown('<div class="sec">Restaurant leaderboard (this window)</div>', unsafe_allow_html=True)
    lb = W.groupby("restaurant_name").agg(
        orders=("order_id", "size"),
        revenue=("order_total_aed", "sum"),
        avg_rating=("rating_food", "mean"),
        cancel_rate=("order_status", lambda s: s.isin(["cancelled", "refunded"]).mean()),
    ).reset_index().sort_values("revenue", ascending=False)
    lb["revenue"] = lb.revenue.map(lambda x: aed(x))
    lb["avg_rating"] = lb.avg_rating.apply(lambda x: f"{x:.2f}" if pd.notna(x) else "—")
    lb["cancel_rate"] = (lb.cancel_rate * 100).round(1).astype(str) + "%"
    lb = lb.rename(columns={"restaurant_name": "Restaurant", "orders": "Orders",
                            "revenue": "Revenue", "avg_rating": "Avg Rating",
                            "cancel_rate": "Cancel Rate"})
    st.dataframe(lb, width="stretch", hide_index=True)

    st.markdown('<div class="sec">Live order feed</div>', unsafe_allow_html=True)
    feed = W.sort_values("placed_at", ascending=False).head(30)[
        ["placed_at", "restaurant_name", "order_channel", "item_count", "order_total_aed", "order_status"]].copy()
    feed["order_channel"] = feed.order_channel.map(CHANNEL_LABEL)
    feed["order_status"] = feed.order_status.map(STATUS_LABEL)
    feed["placed_at"] = feed.placed_at.dt.strftime("%H:%M:%S")
    feed = feed.rename(columns={"placed_at": "Time", "restaurant_name": "Restaurant",
                                "order_channel": "Channel", "item_count": "Items",
                                "order_total_aed": "Total (AED)", "order_status": "Status"})
    st.dataframe(feed, width="stretch", hide_index=True)
