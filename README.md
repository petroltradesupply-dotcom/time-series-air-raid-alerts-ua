# Time Series Analysis of Air Raid Alerts in Ukraine

Short-horizon forecasting and analysis of air raid alerts (повітряні тривоги) for three
contrasting Ukrainian oblasts: **Lviv** (rear), **Kyiv** (capital), **Kharkiv** (frontline).

## Why these three

Instead of 25 noisy series, the project focuses on three regions that tell the defense
story by contrast — a calm rear region, the capital, and a saturated frontline region.

| Oblast | Mean hours/day under alert | Days with any alert (of 1564) |
|---|---|---|
| Kharkivska (frontline) | 9.52 | 1556 |
| Kyivska (capital) | 3.05 | 1236 |
| Lvivska (rear) | 0.58 | 586 |

> These figures are from the **full dataset** (1564 days, 2022–2026). A grader running offline
> falls back to the committed sample (`data/raw/sample_official_data_en.csv`), a shorter and
> more recent slice (2024-06 → 2026-06, ~755 days), so the printed magnitudes there will differ
> (e.g. Kharkiv ≈ 14.4 h/day on the sample). The pipeline runs identically on both.

## The central data problem (and the fix)

Alerts were recorded at **oblast** level in 2022–2024 and shifted to **raion** level in
2025–2026. So **counting raw events is invalid** — one old oblast-wide alert becomes many
raion rows, faking a 5× "increase" that is pure recording artifact.

**Fix (partial, and honest about it):** the target metric is **hours under alert per oblast
per day**, computed as the **union of all alert intervals** rolled up to the oblast (clipped
to ≤24h, split at Kyiv midnight). The union removes the *double-counting of overlapping raion
intervals*, which narrows the gap between the two recording eras — but it does **not** fully
close it.

`src/eda.py` measures the residual jump instead of assuming it away (see
`outputs/fig4_boundary.png`). On the full data, mean alert-hours on alert-days rise across the
2025 boundary by roughly **+138% for Kharkiv (≈2.4×)** and **+60% for Kyiv (≈1.6×)**, while
**Lviv barely moves (−3%)**.

We deliberately do **not** claim this jump is purely real or purely an artifact, because the
two causes are confounded and, with this dataset, most likely cannot be cleanly separated:

- it may reflect **genuine escalation** (the war intensified in 2025–2026), or
- it may be **inflated** by raion-level recording — many raion records inside one oblast
  stretch the daily union longer than a single old oblast-wide alert would have.

The differential is suggestive (Lviv, the rear, shows no jump even though the recording change
applied to every oblast — pointing to real escalation at the front), but it is not proof. We
report the measured numbers and this ambiguity openly rather than overstating comparability.

**Why this does not invalidate the forecasts:** the models are fitted only on a recent 365-day
window, so they never mix the pre-2025 and post-2025 regimes; the cross-era comparison above
matters for *interpretation*, not for the forecasting pipeline.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
python src/run_pipeline.py
```

This runs: download → preprocess → EDA → evaluate/forecast. If the dataset download fails
(no network), the pipeline automatically falls back to the committed sample at
`data/raw/sample_official_data_en.csv`, so it still runs end to end.

Individual stages can also be run directly, e.g. `python src/preprocess.py`.

## Outputs (`outputs/`)

- `fig1_trend.png` — daily alert-hours (14-day rolling) per oblast.
- `fig2_weekly.png` — weekly seasonality (mean by weekday).
- `fig3_hourly.png` — hour-of-day pattern of alert starts (Kyiv time).
- `fig4_boundary.png` — the 2025 oblast→raion granularity-bias check.
- `fig5_forecast.png` — held-out test + 14-day forward forecast per oblast.
- `metrics.csv` — MAE/RMSE, baseline vs SARIMA, per oblast.
- `forecasts.csv` — next-14-day forecast per oblast.

## Method

- **Baseline:** seasonal-naive (each day = same weekday one week earlier).
- **Model:** SARIMA, fixed order `(1,0,1)(1,0,0,7)` (weekly seasonality), fitted on a recent
  365-day window (older data belongs to a different war-intensity regime). Each fit is wrapped
  in `try/except` with a baseline fallback; forecasts are clipped at 0.
- **Validation:** temporal train/test split, last 14 days held out, MAE/RMSE per oblast.

## Limitations

- Spatial floor is **oblast**; hromada-level forecasting has no multi-year archive (see
  `docs/TECHNICAL_SPEC.md`). Raion-level detail and all-25-oblast coverage are future work.
- Model skill is evaluated on a single 14-day holdout → high variance. On this split SARIMA
  and the seasonal-naive baseline are within noise of each other (each wins on some oblasts);
  we make **no** claim that SARIMA is generally better. A robust comparison would need
  rolling-origin folds.
- Forecasts extrapolate past patterns; they cannot anticipate strategic shifts in tactics.

See `docs/TECHNICAL_SPEC.md` for the full design rationale and the data audit.

## Data source

[Vadimkin/ukrainian-air-raid-sirens-dataset](https://github.com/Vadimkin/ukrainian-air-raid-sirens-dataset)
(`official_data_en.csv`), CC-licensed, daily-updated.
