# Time Series Analysis of Air Raid Alerts in Ukraine

The project has **two complementary layers**, fed by two sources:

- **Layer 1 — History & forecast (backbone).** A multi-year series (2022 → today) →
  short-horizon **forecasting for all 25 oblasts**. The series is **spliced**: deep history
  from the **Vadimkin** archive, and the **fresh last month from the official alerts.in.ua API**.
  This is where the *time-series modelling* lives, because a forecast needs years of history.
- **Layer 2 — Current & official (fresh).** The **last month for all of Ukraine** at
  **hromada / raion** granularity from **alerts.in.ua** → descriptive situational analysis.
  This is where the *up-to-date, fine-grained* picture lives.

> **Why two sources?** A long history exists only in the Vadimkin archive (it feeds the
> forecast). The freshest, official, hromada-level data comes from the alerts.in.ua API — but
> only for the last ~month, far too short to forecast. **So: history = Vadimkin, current = alerts.in.ua.**
> A cross-check (`src/compare_sources.py`) confirmed the two agree over the last week
> (correlation **1.000**, mean diff 0.49 h/oblast), so splicing them introduces **no seam**.

---

# Layer 1 — History & forecast (all 25 oblasts)

The forecast covers **all 25 oblasts** (common to both sources). Detailed charts use three
contrasting ones — **Lviv** (rear), **Kyiv** (capital), **Kharkiv** (frontline) — because 25
lines on one plot are unreadable; `metrics.csv` and `forecasts.csv` still cover all 25.

| Oblast | Mean hours/day under alert | Days with any alert (of ~1564) |
|---|---|---|
| Kharkivska (frontline) | 9.5 | 1556 |
| Kyivska (capital) | 3.0 | 1236 |
| Lvivska (rear) | 0.6 | 586 |

The west↔east gradient is the headline result (`fig6_all_oblasts_forecast.png`): frontline
oblasts (Dnipro, Kharkiv, Sumy, Zaporizhzhia, Donetsk ≈ 21–24 h/day forecast) sit under
near-continuous alert, while the western rear (Lviv, Ternopil, Ivano-Frankivsk, Zakarpattia
≈ 0.2 h/day) is almost quiet. Luhansk reads ~0 — it is occupied and not meaningfully tracked
in the archive (a data artifact, not reality).

## The spliced series (history + fresh)

```
forecast series =  Vadimkin [ 2022 ... cutoff )  +  alerts.in.ua [ cutoff ... today ]
                   └─ deep history ─┘                └─ fresh official last month ─┘   (cutoff ≈ 30 days ago)
```

`src/build_spliced.py` builds this and is the **default** data step in the pipeline. If no
alerts.in.ua pull is present it **falls back to pure Vadimkin**, so the pipeline always runs.

## The central data problem (and the fix)

Alerts were recorded at **oblast** level in 2022–2024 and shifted to **raion** level in
2025–2026, so **counting raw events is invalid** — one old oblast-wide alert becomes many raion
rows, faking a 5× "increase" that is pure recording artifact.

**Fix (partial, honest):** the target metric is **hours under alert per oblast per day**, the
**union of all alert intervals** rolled up to the oblast (clipped to ≤24h, split at Kyiv
midnight). The union removes the double-counting of overlapping raion intervals but does **not**
fully close the era gap. `src/eda.py` *measures* the residual jump instead of assuming it away
(≈ **+138% for Kharkiv**, **+60% for Kyiv**, **−3% for Lviv**). We do **not** claim this is
purely real or purely an artifact — genuine 2025 escalation and finer raion recording are
confounded and cannot be cleanly separated. The forecast is unaffected: models fit only a recent
365-day window, never mixing the pre/post-2025 regimes.

## Method

- **Baseline:** seasonal-naive (each day = same weekday one week earlier).
- **Model:** SARIMA, fixed order `(1,0,1)(1,0,0,7)`, fit on a recent 365-day window; each fit
  wrapped in `try/except` with a baseline fallback; forecasts clipped ≥0.
- **Validation:** temporal train/test split, last 14 days held out, MAE/RMSE per oblast.
- **Result:** SARIMA fitted in 25/25 oblasts, beats baseline (MAE) in 17/25; mean MAE
  1.38 vs 1.83. Single 14-day split → high-variance estimate, so no strong superiority claim.

## Outputs (Layer 1)

- `fig1_trend.png`, `fig2_weekly.png`, `fig3_hourly.png` — trend / weekly / hour-of-day (3 oblasts).
- `fig4_boundary.png` — the 2025 oblast→raion granularity-bias check.
- `fig5_forecast.png` — held-out test + 14-day forecast (3 representative oblasts).
- `fig6_all_oblasts_forecast.png` — 14-day forecast ranked across **all 25 oblasts**.
- `metrics.csv`, `forecasts.csv` — MAE/RMSE and the 14-day forecast for all 25 oblasts.

---

# Layer 2 — Current & official snapshot (alerts.in.ua, last month, all Ukraine)

Pulled live from **alerts.in.ua** across all oblasts, at the granularity each alert was actually
issued (`raion` / `hromada` / `city` / `oblast`). One month is too short to forecast, so this
layer is **descriptive** and adds the **hromada-level** detail the historical archive lacks.

Same granularity-robustness principle: a frontline oblast replicates one wide alert across every
raion, and a locality appears as both `city` and `hromada`, so we collapse to **union episodes**
(never sums) and report hromadas separately. Last-month snapshot ≈ 12,236 alerts.

## Outputs (Layer 2)

- `aiu_daily_timeline.png` — daily intensity + # oblasts under alert, peak days.
- `aiu_hour_of_day.png` — when episodes start (Kyiv time), frontline vs rear.
- `aiu_top_hromadas.png` — top hromadas by hours under alert.
- `aiu_alert_types.png` — alert-type mix, overall vs frontline.
- `aiu_oblast_summary.csv` — per-oblast union-hours, regions, alert counts.

---

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run

**Forecast (Layer 1)** — runs end to end with no credentials:

```bash
python src/run_pipeline.py        # download → splice → EDA → forecast (all 25 oblasts)
```

Without an alerts.in.ua pull it uses pure Vadimkin (the splice falls back automatically).

**Add the fresh official month + Layer-2 analysis** — needs a free API token:

```bash
echo 'ALERTS_IN_UA_TOKEN=<your-token>' >> .env    # .env is gitignored, never committed
python src/alerts_fetch.py            # ~14 min (history endpoint rate-limited to 2 req/min)
python src/alerts_month_analysis.py   # Layer-2 figures
python src/run_pipeline.py            # now the forecast uses the spliced (fresher) series
python src/compare_sources.py         # optional: cross-check the two sources
```

## Limitations

- The **forecast** floor is **oblast** — hromada-level forecasting has no multi-year archive, so
  it stays descriptive (Layer 2). Single 14-day holdout → high-variance skill estimate.
- Occupied Luhansk/Crimea are not meaningfully tracked in the archive; their forecasts are
  degenerate and should be read as "no data", not "no alerts".
- Forecasts extrapolate past patterns; they cannot anticipate strategic shifts in tactics.
- Layer 2 is one month — a situational snapshot, not a trend.

See `docs/TECHNICAL_SPEC.md` for the full design rationale and data audit.

## Data sources

- **History / forecast:** [Vadimkin/ukrainian-air-raid-sirens-dataset](https://github.com/Vadimkin/ukrainian-air-raid-sirens-dataset)
  (`official_data_en.csv`), CC-licensed, daily-updated.
- **Current / official:** [alerts.in.ua API](https://devs.alerts.in.ua/) — real-time + last-month
  history, hromada granularity, personal API token required.
