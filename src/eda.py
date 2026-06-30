"""Exploratory analysis + the quantified granularity-bias check.

Produces figures in outputs/ and prints the boundary-bias measurement that the
spec requires (we MEASURE the 2025 oblast->raion shift, not hand-wave it).
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from config import (
    PROCESSED_CSV, RAW_CSV, SAMPLE_CSV, OUTPUTS, TIMEZONE, ensure_dirs,
    REPRESENTATIVE as OBLASTS,   # detailed EDA charts use 3 representative oblasts
)

BOUNDARY = pd.Timestamp("2025-01-01")
COLORS = {"Kharkivska oblast": "#d62728",   # frontline - red
          "Kyivska oblast": "#1f77b4",      # capital - blue
          "Lvivska oblast": "#2ca02c"}      # rear - green


def load_processed() -> pd.DataFrame:
    df = pd.read_csv(PROCESSED_CSV, parse_dates=["date"])
    return df


def plot_trend(df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(12, 5))
    for oblast in OBLASTS:
        g = df[df["oblast"] == oblast].set_index("date")
        roll = g["alert_hours"].rolling(14, min_periods=1).mean()
        ax.plot(roll.index, roll, label=oblast, color=COLORS[oblast], lw=1.2)
    ax.axvline(BOUNDARY, color="gray", ls="--", lw=1, label="oblast->raion shift")
    ax.set_title("Daily hours under air-raid alert (14-day rolling mean)")
    ax.set_ylabel("hours / day")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUTS / "fig1_trend.png", dpi=110)
    plt.close(fig)


def plot_weekly(df: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    for oblast in OBLASTS:
        g = df[df["oblast"] == oblast].copy()
        g["dow"] = g["date"].dt.dayofweek
        means = g.groupby("dow")["alert_hours"].mean().reindex(range(7))
        ax.plot(days, means.values, marker="o", label=oblast, color=COLORS[oblast])
    ax.set_title("Weekly seasonality: mean alert-hours by weekday")
    ax.set_ylabel("hours / day")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUTS / "fig2_weekly.png", dpi=110)
    plt.close(fig)


def plot_hourly(raw: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(9, 4.5))
    raw = raw[raw["oblast"].isin(OBLASTS)].copy()
    raw["hour"] = pd.to_datetime(raw["started_at"], utc=True).dt.tz_convert(
        TIMEZONE).dt.hour
    for oblast in OBLASTS:
        g = raw[raw["oblast"] == oblast]
        share = g["hour"].value_counts(normalize=True).reindex(range(24),
                                                               fill_value=0) * 100
        ax.plot(share.index, share.values, marker=".", label=oblast,
                color=COLORS[oblast])
    ax.set_title("Hour-of-day pattern of alert starts (Kyiv time)")
    ax.set_xlabel("hour of day")
    ax.set_ylabel("% of alerts")
    ax.set_xticks(range(0, 24, 2))
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUTS / "fig3_hourly.png", dpi=110)
    plt.close(fig)


def boundary_bias_check(df: pd.DataFrame):
    """MEASURE the granularity effect: hours per alert-day before vs after 2025.

    If finer (raion) recording inflated alert-hours, the mean duration on days
    that HAD an alert would jump at the boundary. We report the measured change.
    """
    print("\n[eda] Granularity-bias check (mean alert-hours on alert-days):")
    print(f"  {'oblast':<20} {'pre-2025':>9} {'2025+':>9} {'change':>9}")
    rows = []
    for oblast in OBLASTS:
        g = df[(df["oblast"] == oblast) & (df["any_alert"] == 1)]
        pre = g[g["date"] < BOUNDARY]["alert_hours"].mean()
        post = g[g["date"] >= BOUNDARY]["alert_hours"].mean()
        chg = (post - pre) / pre * 100 if pre else float("nan")
        rows.append((oblast, pre, post, chg))
        print(f"  {oblast:<20} {pre:9.2f} {post:9.2f} {chg:+8.1f}%")
    print("  -> interpretation: a large positive change would mean the metric is "
          "still\n     inflated by finer recording; small/mixed = union largely "
          "neutralized it.")

    # monthly visual with boundary line
    fig, ax = plt.subplots(figsize=(12, 5))
    for oblast in OBLASTS:
        g = df[df["oblast"] == oblast].set_index("date")
        monthly = g["alert_hours"].resample("MS").mean()
        ax.plot(monthly.index, monthly, label=oblast, color=COLORS[oblast])
    ax.axvline(BOUNDARY, color="gray", ls="--", lw=1, label="oblast->raion shift")
    ax.set_title("Monthly mean alert-hours/day — boundary continuity check")
    ax.set_ylabel("hours / day")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUTS / "fig4_boundary.png", dpi=110)
    plt.close(fig)
    return rows


def main():
    ensure_dirs()
    df = load_processed()
    raw_path = RAW_CSV if RAW_CSV.exists() else SAMPLE_CSV
    raw = pd.read_csv(raw_path, usecols=["oblast", "started_at"])
    plot_trend(df)
    plot_weekly(df)
    plot_hourly(raw)
    boundary_bias_check(df)
    print(f"\n[eda] figures written to {OUTPUTS}")


if __name__ == "__main__":
    main()
