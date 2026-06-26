# Technical Specification — Time Series Analysis of Air Raid Alerts in Ukraine

> Status: APPROVED (lean scope, ~6h budget). Decisions are grounded in a real data audit,
> and the scope was deliberately cut after an adversarial review to prioritize a WORKING
> repo + the iteration log (the primary graded signals) over invisible modeling polish.

## 1. Problem & Goal

Analyze the historical time series of air raid alerts (повітряні тривоги) for **three
contrasting Ukrainian oblasts** and build a short-horizon forecast.

**Scope (deliberately narrow):** three oblasts chosen for maximum contrast —
- **Lvivska oblast** — rear / west, low and intermittent alert activity.
- **Kyivska oblast** — capital region, medium activity.
- **Kharkivska oblast** — frontline, near-constant high activity.

The task does not require all of Ukraine; three contrasting regions tell the defense story
(rear vs. capital vs. frontline) better than 25 noisy series.

**Deliverables:**
- A cleaned, granularity-robust daily series per oblast.
- EDA: trend, weekly seasonality, hour-of-day pattern, anomalies, and the rear/capital/frontline contrast.
- A 14-day forecast per oblast, validated on a held-out window.
- An honest baseline-vs-model comparison (MAE / RMSE).

## 2. Data Source

**Chosen:** `Vadimkin/ukrainian-air-raid-sirens-dataset`, `official_data_en.csv` (direct CSV,
no API, daily-updated). Already in `data/raw/`.

**Audited facts (verified on file):** 273,923 events, 2022-03-15 → 2026-06-25 (UTC); columns
`oblast, raion, hromada, level, started_at, finished_at, source`; no missing timestamps; all
UTC; 1564/1564 days present (no gaps).

**Rejected (with reason, kept for the iteration log):**
- **Ubilling API** — current state only, oblast-level, no archive.
- **alerts.in.ua API** — hromada-level but ~7-day token approval → unavailable before deadline.
- **air-alarms.in.ua / Kaggle** — oblast-level only.

## 3. Granularity Decision

Alerts shifted from oblast-level recording (2022-2024) to raion-level (2025-2026): oblast-level
events fell 43,270 (2024) → 326 (2026); raion-level rose to 55,287 (2026). **Therefore raw
event counts are NOT comparable over time.**

- **Analysis level = oblast.** It is the only level to which *every* alert maps across *all*
  years (the `oblast` column is filled in 100% of rows). Raion-/hromada-level rows are rolled
  UP to their oblast.
- **Hromada / raion forecasting, all 25 oblasts → out of scope** (Future Work, §8). Hromada has
  no multi-year archive; 25-oblast × per-region SARIMA is too much to validate reliably in 6h.

## 4. Target Metric — granularity-robust "alert-hours per oblast per day"

Raw counts are contaminated, so the target is **hours under alert per oblast per day**:

1. Parse timestamps, convert UTC → Europe/Kyiv (correct day boundaries + hour-of-day).
2. Clip each alert's duration to ≤ 24h (kills broken `finished_at`; verified max ≈ 604 days,
   1,117 alerts > 24h).
3. For each (oblast, day): **union of all alert intervals** in that oblast (merge overlapping
   raion/hromada/oblast alerts into one), sum covered minutes → hours. Collapses
   raion-multiplicity so one real event ≈ one interval regardless of how many rows it was.
4. Cap daily total at 24h.

**Granularity-bias check (REQUIRED, not assumed):** the union removes raion-multiplicity but a
finer recording can still inflate oblast alert-hours after 2025 (more sub-areas → more days
with ≥1 active interval). EDA must **quantify** this: compare monthly alert-hours and a binary
"any-alert-day" series across the 2025 boundary and report the measured shift. If the shift is
material, say so in Limitations rather than hand-waving it. (This measured correction is itself
strong material for the process log.)

## 5. Pipeline

```
src/
  download_data.py   # fetch official_data_en.csv into data/raw/ (idempotent, skips if present)
  preprocess.py      # event log -> filter 3 oblasts -> clean/clip -> daily union alert_hours
  eda.py             # plots + the quantified boundary-bias check
  model.py           # seasonal-naive baseline + SARIMA(fixed order), per-oblast, robust
  evaluate.py        # temporal split, MAE/RMSE, baseline-vs-SARIMA table
  run_pipeline.py    # end-to-end one command
outputs/             # figures (.png), metrics.csv, forecasts.csv
data/processed/      # tidy daily series cached as CSV
```

## 6. Modeling & Validation (hardened per review)

- **Temporal split only** (no shuffle): train = all but last 14 days, test = last 14 days.
- Trim the incomplete trailing day(s) (data ends 2026-06-25) before modeling.
- **Baseline (v1):** seasonal-naive — each day = same weekday one week earlier.
- **Model (v2):** SARIMA with a **fixed small order `(1,0,1)(1,0,0,7)`** (weekly seasonality).
  - Fit on a recent window (~365 days) per oblast (multi-year regime shifts break stationarity).
  - **Every fit wrapped in `try/except`**: on failure → fall back to baseline for that oblast,
    log the failure. One bad fit never breaks the run.
  - **Clip forecasts at 0** (alert-hours are non-negative; SARIMA can go negative on near-zero
    series like Lviv).
- **Metrics:** MAE & RMSE per oblast on the held-out window; report baseline vs SARIMA in a table.
- **Single 14-day split is a noisy skill estimate** — do NOT overclaim "SARIMA beats baseline".
  If time permits, add 2-3 rolling-origin folds; otherwise state the single-split caveat explicitly.
- **Forecast:** refit on full clean data, output next-14-day forecast per oblast (clipped ≥0).

## 7. Reproducibility (graded: "WORKING repo")

- `requirements.txt` with **pinned** versions (pandas, numpy, statsmodels, matplotlib).
- `README.md` with exact run commands; verified in a **clean venv** EARLY, not at the last hour.
- A small **vendored sample CSV** committed as fallback so `run_pipeline.py` runs without network
  if the GitHub download fails for the grader.
- 27MB raw CSV is git-ignored (download script fetches it).

## 8. Limitations & Future Work (stated honestly)

- Spatial floor is oblast; hromada/raion forecasting and all-25-oblast coverage are Future Work.
- "Oblast under alert" = "any part of the oblast under alert"; intra-oblast detail pre-2025
  does not exist in the data.
- Single train/test split (unless rolling folds are added) → skill estimate is high-variance.
- Forecasts extrapolate past patterns; they cannot anticipate strategic shifts in tactics.

## 9. Iteration Narrative (for the AI-log / reflection)

- **v1:** naive raw event count + naive baseline → found (a) raion/oblast granularity artifact,
  (b) runaway-duration data errors, (c) over-ambitious 2-tier / 140-model scope for a 6h deadline.
- **v2:** granularity-robust alert-hours metric (union + clip), 3-oblast contrast, fixed-order
  SARIMA with try/except + 0-clip, measured boundary-bias, reproducible repo.
- Source iteration: rejected Ubilling (current-only) and alerts.in.ua (7-day token) on evidence.

## 10. Stack

Python 3, `pandas`, `numpy`, `statsmodels` (SARIMA), `matplotlib`. No heavy ML deps.
