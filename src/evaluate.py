"""Validate baseline vs SARIMA on a held-out window, then forecast forward.

Outputs:
  outputs/metrics.csv     - MAE/RMSE per oblast for baseline and SARIMA
  outputs/forecasts.csv   - next-N-day forecast per oblast
  outputs/fig5_forecast.png
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from config import (
    PROCESSED_CSV, OUTPUTS, OBLASTS, REPRESENTATIVE, TEST_DAYS, FORECAST_DAYS,
    ensure_dirs,
)
from model import seasonal_naive_forecast, sarima_forecast

COLORS = {"Kharkivska oblast": "#d62728",
          "Kyivska oblast": "#1f77b4",
          "Lvivska oblast": "#2ca02c"}


def mae(actual, pred):
    return float(np.mean(np.abs(np.asarray(actual) - np.asarray(pred))))


def rmse(actual, pred):
    return float(np.sqrt(np.mean((np.asarray(actual) - np.asarray(pred)) ** 2)))


def evaluate():
    ensure_dirs()
    df = pd.read_csv(PROCESSED_CSV, parse_dates=["date"])

    metric_rows, fc_rows = [], []
    fig, axes = plt.subplots(len(REPRESENTATIVE), 1, figsize=(12, 10), sharex=False)
    ax_by_oblast = dict(zip(REPRESENTATIVE, axes))

    for oblast in OBLASTS:
        s = (df[df["oblast"] == oblast]
             .set_index("date")["alert_hours"].sort_index())
        if len(s) <= TEST_DAYS + 7:
            continue                                   # too short to evaluate
        train, test = s.iloc[:-TEST_DAYS], s.iloc[-TEST_DAYS:]

        base_fc = seasonal_naive_forecast(train, TEST_DAYS)
        sar_fc, used = sarima_forecast(train, TEST_DAYS)

        metric_rows.append({
            "oblast": oblast,
            "baseline_MAE": mae(test, base_fc), "baseline_RMSE": rmse(test, base_fc),
            "sarima_MAE": mae(test, sar_fc), "sarima_RMSE": rmse(test, sar_fc),
            "sarima_fitted": used,
        })

        # forward forecast: refit on the full series
        future_fc, used_f = sarima_forecast(s, FORECAST_DAYS)
        future_dates = pd.date_range(s.index[-1] + pd.Timedelta(days=1),
                                     periods=FORECAST_DAYS, freq="D")
        fc_model = "SARIMA" if used_f else "baseline"
        for d, v in zip(future_dates, future_fc):
            fc_rows.append({"oblast": oblast, "date": d.date(),
                            "forecast_alert_hours": round(float(v), 2),
                            "model": fc_model})

        # only the representative oblasts are plotted (25 subplots is unreadable)
        ax = ax_by_oblast.get(oblast)
        if ax is not None:
            color = COLORS.get(oblast, "#d62728")
            hist = s.iloc[-60:]
            ax.plot(hist.index, hist.values, color="black", lw=1, label="actual")
            ax.plot(test.index, sar_fc, color=color, ls="-", marker=".",
                    label="SARIMA (test)")
            ax.plot(test.index, base_fc, color="gray", ls=":", label="baseline (test)")
            ax.plot(future_dates, future_fc, color=color, ls="--",
                    label=f"forecast +{FORECAST_DAYS}d")
            ax.set_title(f"{oblast} — alert-hours/day")
            ax.set_ylabel("hours")
            ax.legend(fontsize=8, ncol=4)

    fig.suptitle("Forecast — representative oblasts (metrics.csv covers all 25)")
    fig.tight_layout()
    fig.savefig(OUTPUTS / "fig5_forecast.png", dpi=110)
    plt.close(fig)

    metrics = pd.DataFrame(metric_rows).sort_values("sarima_MAE", ascending=False)
    metrics.to_csv(OUTPUTS / "metrics.csv", index=False)
    pd.DataFrame(fc_rows).to_csv(OUTPUTS / "forecasts.csv", index=False)

    better = int((metrics["sarima_MAE"] < metrics["baseline_MAE"]).sum())
    fitted = int(metrics["sarima_fitted"].sum())
    print(f"\n[evaluate] held-out test ({TEST_DAYS} days), {len(metrics)} oblasts:")
    print(f"[evaluate] SARIMA fitted in {fitted}/{len(metrics)}; "
          f"beat baseline (MAE) in {better}/{len(metrics)}; "
          f"mean MAE baseline={metrics['baseline_MAE'].mean():.2f} "
          f"SARIMA={metrics['sarima_MAE'].mean():.2f}")
    print("[evaluate] NOTE: single 14-day split -> high-variance estimate.")
    print("\nNoisiest (highest SARIMA MAE) — frontline oblasts:")
    print(metrics.head(5).to_string(index=False))
    print("\nCalmest (lowest SARIMA MAE) — rear oblasts:")
    print(metrics.tail(5).to_string(index=False))
    print(f"\n[evaluate] full table -> metrics.csv; figures -> fig5_forecast.png")
    return metrics


if __name__ == "__main__":
    evaluate()
