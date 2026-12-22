> MAIB Term-1 Data Visualisation final submission. Saffron Group is a fictional restaurant brand; the 12-month dataset is produced by `generate.py` and the live feed by `streaming/producer.py`.

---

# Saffron Group — Restaurant Analytics

A Dubai restaurant-brand analytics project with two dashboards over the same
data: a static 12-month dataset for deep analysis, and a live streaming feed
for real-time operations monitoring with fuzzy-logic alerting.

## Architecture

```
config.py / generate.py   -> dataset/*.csv        12-month static dataset
                              (generation script, not needed to run the apps)

docker-compose.yml        -> Postgres container    the live data store
streaming/schema.sql      -> tables: history + live orders share the same
                              tables, told apart by an order's `source` column
streaming/seed_from_csv.py -> loads dataset/*.csv into Postgres once, as the
                              historical baseline (source='history')
streaming/producer.py     -> runs forever, streams new orders into Postgres
                              (source='live') using the same demand model as
                              generate.py, keyed to real wall-clock time.
                              Also randomly injects operational incidents
                              (courier delay / kitchen overload / cancellation
                              spike) so the alert system has real signal.
streaming/incident_ctl.py -> shared read/write helper for the `incidents`
                              table — used by producer.py (auto incidents)
                              and app_live.py (manual "trigger incident" demo
                              control). Incidents live in Postgres, not in a
                              process's memory, so either source affects the
                              orders the producer generates next.
streaming/alerts.py       -> fuzzy-logic engine (scikit-fuzzy): five metrics
                              (late deliveries, cancellations, rating drop,
                              volume vs baseline, kitchen load) -> Low / Medium
                              / High / Critical, combined into one Executive
                              risk index. Also logs risk_snapshots for the
                              trend chart.
theme.py                  -> shared color palette / formatters for both apps

app.py       (port 8504)  -> the full analysis suite (Data Overview,
                              Descriptive, Diagnostic, Segmentation,
                              Predictive, Prescriptive, What-If) reading
                              everything in Postgres — history + live.
app_live.py  (port 8501)  -> Executive tab (fuzzy alerts, risk trend, active
                              incidents) + Live Operations tab (real-time
                              order stream, channel mix, leaderboard).
```

## Run it

**One command** (after Docker Desktop is running):

```powershell
.\start_all.ps1
```

This brings up Postgres, seeds it if empty, starts the streamer, and opens
both dashboards in new terminal windows.

**Or step by step:**

```powershell
docker compose up -d                      # start Postgres
pip install -r requirements.txt -r requirements-live.txt
python streaming/seed_from_csv.py         # once, loads the 12mo history
python streaming/producer.py              # keep running, streams live orders
streamlit run app_live.py --server.port 8501    # in another terminal
streamlit run app.py --server.port 8504         # in another terminal
```

Stop the streamer with Ctrl+C. Stop Postgres with `docker compose down` (add
`-v` to also wipe the seeded data).

## Notes

- Both dashboards read live from the same Postgres instance — `app.py`'s
  analysis pages grow to include new orders as the streamer runs; `app_live.py`
  is purpose-built for watching that happen in real time.
- The producer keeps `orders`/`order_items` (source='live') and `incidents`
  bounded to the trailing 6 hours automatically — safe to leave running for a
  long demo.
- `app_live.py`'s sidebar has a "Demo controls" expander to trigger an
  incident on demand instead of waiting for a random one.
- The **Order streaming** toggle at the top of `app_live.py`'s sidebar
  pauses/resumes the producer (backed by `stream_control` in Postgres, so it
  takes effect within one tick and survives a producer restart) — useful to
  freeze the numbers mid-demo without stopping the streamer process.
- `DATABASE_URL` env var overrides the default local connection string
  (`streaming/db.py`) if you're not running Postgres on `localhost:5432`.
