"""Descriptive summary of the last-month, all-Ukraine alert snapshot pulled from
the alerts.in.ua API (data/processed/alerts_in_ua_month.csv).

This is a SNAPSHOT layer, separate from the multi-year forecasting pipeline: one
month is far too short to forecast, so here we describe — which regions were hit
most, total time under alert, and the alert-type mix — at the granularity the
alerts were actually issued (mostly raion).

Outputs:
  outputs/aiu_oblast_summary.csv   - per-oblast totals
  outputs/aiu_top_regions.png      - top regions by hours under alert
  outputs/aiu_alert_types.png      - alert-type breakdown
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from config import DATA_PROCESSED, OUTPUTS, MAX_ALERT_HOURS, ensure_dirs

SRC = DATA_PROCESSED / "alerts_in_ua_month.csv"


def _union_hours(intervals):
    intervals = sorted(intervals)
    total = 0.0
    cs, ce = intervals[0]
    for s, e in intervals[1:]:
        if s <= ce:
            ce = max(ce, e)
        else:
            total += (ce - cs).total_seconds()
            cs, ce = s, e
    total += (ce - cs).total_seconds()
    return total / 3600.0


def region_hours(df):
    """Union alert-hours per (oblast, region) — robust to overlapping intervals."""
    out = []
    for (ob, region), g in df.groupby(["queried_oblast_name", "location_title"]):
        ivs = list(zip(g["start"], g["end"]))
        out.append({"oblast": ob, "region": region,
                    "n_alerts": len(g), "alert_hours": _union_hours(ivs)})
    return pd.DataFrame(out)


def main():
    ensure_dirs()
    if not SRC.exists():
        raise SystemExit(f"{SRC} not found — run `python src/alerts_fetch.py` first.")
    df = pd.read_csv(SRC)
    df["start"] = pd.to_datetime(df["started_at"], utc=True)
    # ongoing alerts (finished_at empty) are dropped for duration; counted elsewhere
    df["end"] = pd.to_datetime(df["finished_at"], utc=True)
    n_ongoing = int(df["end"].isna().sum())
    dur = df.dropna(subset=["end"]).copy()
    dur = dur[dur["end"] > dur["start"]]
    cap = pd.Timedelta(hours=MAX_ALERT_HOURS)
    too_long = (dur["end"] - dur["start"]) > cap
    dur.loc[too_long, "end"] = dur.loc[too_long, "start"] + cap

    print(f"[aiu-summary] {len(df)} alerts | {n_ongoing} ongoing(no end) | "
          f"levels: {df['location_type'].value_counts().to_dict()}")
    print(f"[aiu-summary] period {df['start'].min()} .. {df['start'].max()}")

    reg = region_hours(dur).sort_values("alert_hours", ascending=False)

    # Oblast level = UNION of all intervals in the oblast ("hours the oblast was
    # under alert anywhere"), NOT the sum of per-region hours: frontline oblasts
    # replicate one wide alert across every raion, so summing double-counts.
    ob_rows = []
    for oblast, g in dur.groupby("queried_oblast_name"):
        ob_rows.append({
            "oblast": oblast,
            "n_regions": g["location_title"].nunique(),
            "n_alerts": len(g),
            "alert_hours_union": _union_hours(list(zip(g["start"], g["end"]))),
        })
    ob = (pd.DataFrame(ob_rows).set_index("oblast")
          .sort_values("alert_hours_union", ascending=False))
    ob.to_csv(OUTPUTS / "aiu_oblast_summary.csv")

    print("\nTop 10 oblasts by hours under alert (last month):")
    print(ob.head(10).to_string())
    print("\nTop 12 regions (raion/city) by hours under alert:")
    print(reg.head(12).to_string(index=False))

    # chart: top regions
    top = reg.head(15)[::-1]
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(top["oblast"] + " / " + top["region"], top["alert_hours"], color="#d62728")
    ax.set_title("Top 15 regions by hours under alert — last month (alerts.in.ua)")
    ax.set_xlabel("hours under alert")
    fig.tight_layout()
    fig.savefig(OUTPUTS / "aiu_top_regions.png", dpi=110)
    plt.close(fig)

    # chart: alert types
    types = df["alert_type"].value_counts()
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(types.index, types.values, color="#1f77b4")
    ax.set_title("Alert-type mix — last month, all Ukraine")
    ax.set_ylabel("count")
    plt.xticks(rotation=20, ha="right")
    fig.tight_layout()
    fig.savefig(OUTPUTS / "aiu_alert_types.png", dpi=110)
    plt.close(fig)
    print(f"\n[aiu-summary] wrote outputs/aiu_oblast_summary.csv + 2 figures")


if __name__ == "__main__":
    main()
