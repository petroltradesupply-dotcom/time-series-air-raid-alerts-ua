"""Deeper analysis of the last-month, all-Ukraine alert snapshot (alerts.in.ua).

Everything is computed on UNION episodes per oblast (overlapping/replicated raion
rows merged into one episode) so the frontline replication of a single wide alert
across many raions does not double-count. Hours = union; counts = merged episodes.

Outputs (outputs/):
  aiu_daily_timeline.png   - oblasts-under-alert and union-hours per day
  aiu_hour_of_day.png      - alert-start hour profile (Kyiv), frontline vs rear
  aiu_top_hromadas.png     - top hromada/city locations by hours under alert
  aiu_alert_types.png      - alert-type mix overall and on the frontline
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from config import DATA_PROCESSED, OUTPUTS, TIMEZONE, MAX_ALERT_HOURS, ensure_dirs
from preprocess import _split_by_day

SRC = DATA_PROCESSED / "alerts_in_ua_month.csv"
FRONTLINE = {"Дніпропетровська", "Донецька", "Запорізька", "Харківська",
             "Сумська", "Чернігівська", "Херсонська", "Луганська", "Миколаївська"}


def merge_union(intervals):
    """Merge overlapping (start, end) into disjoint episodes."""
    intervals = sorted(intervals)
    out = []
    cs, ce = intervals[0]
    for s, e in intervals[1:]:
        if s <= ce:
            ce = max(ce, e)
        else:
            out.append((cs, ce))
            cs, ce = s, e
    out.append((cs, ce))
    return out


def load_episodes():
    df = pd.read_csv(SRC)
    df["start"] = pd.to_datetime(df["started_at"], utc=True).dt.tz_convert(TIMEZONE)
    df["end"] = pd.to_datetime(df["finished_at"], utc=True).dt.tz_convert(TIMEZONE)
    df = df.dropna(subset=["end"])
    df = df[df["end"] > df["start"]]
    cap = pd.Timedelta(hours=MAX_ALERT_HOURS)
    too_long = (df["end"] - df["start"]) > cap
    df.loc[too_long, "end"] = df.loc[too_long, "start"] + cap

    # restrict to the genuine last-month window (drop the perpetual 2022 outlier)
    win_end = df["end"].max()
    win_start = win_end - pd.Timedelta(days=31)
    df = df[df["start"] >= win_start]

    episodes = []
    for oblast, g in df.groupby("queried_oblast_name"):
        for s, e in merge_union(list(zip(g["start"], g["end"]))):
            episodes.append({"oblast": oblast, "start": s, "end": e,
                             "hours": (e - s).total_seconds() / 3600.0})
    ep = pd.DataFrame(episodes)
    return df, ep, win_start, win_end


def daily_timeline(ep, win_start, win_end):
    days = pd.date_range(win_start.normalize(), win_end.normalize(), freq="D")
    hours_by_day = {d.date(): 0.0 for d in days}
    obl_by_day = {d.date(): set() for d in days}
    for _, r in ep.iterrows():
        for d, ss, ee in _split_by_day(r["start"], r["end"]):
            if d in hours_by_day:
                hours_by_day[d] += (ee - ss).total_seconds() / 3600.0
                obl_by_day[d].add(r["oblast"])
    s_hours = pd.Series(hours_by_day).sort_index()
    s_obl = pd.Series({k: len(v) for k, v in obl_by_day.items()}).sort_index()

    fig, ax1 = plt.subplots(figsize=(12, 5))
    ax1.bar(s_hours.index, s_hours.values, color="#d62728", alpha=0.7,
            label="oblast-union hours/day (all UA)")
    ax1.set_ylabel("total oblast-hours under alert / day", color="#d62728")
    ax2 = ax1.twinx()
    ax2.plot(s_obl.index, s_obl.values, color="#1f77b4", marker=".",
             label="# oblasts under alert")
    ax2.set_ylabel("# oblasts under alert", color="#1f77b4")
    ax1.set_title("Daily air-raid intensity — last month, all Ukraine")
    fig.tight_layout()
    fig.savefig(OUTPUTS / "aiu_daily_timeline.png", dpi=110)
    plt.close(fig)
    top = s_hours.sort_values(ascending=False).head(3)
    return s_hours, top


def hour_of_day(ep):
    ep = ep.copy()
    ep["hour"] = ep["start"].dt.hour
    fig, ax = plt.subplots(figsize=(9, 4.5))
    for label, mask, color in [
        ("all Ukraine", ep["oblast"].notna(), "#444444"),
        ("frontline", ep["oblast"].isin(FRONTLINE), "#d62728"),
        ("rear", ~ep["oblast"].isin(FRONTLINE), "#2ca02c"),
    ]:
        sub = ep[mask]
        share = (sub["hour"].value_counts(normalize=True)
                 .reindex(range(24), fill_value=0) * 100)
        ax.plot(share.index, share.values, marker=".", label=label, color=color)
    ax.set_title("When do alert episodes start? (Kyiv time, last month)")
    ax.set_xlabel("hour of day")
    ax.set_ylabel("% of episodes")
    ax.set_xticks(range(0, 24, 2))
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUTS / "aiu_hour_of_day.png", dpi=110)
    plt.close(fig)


def top_hromadas(df):
    # hromada-level only: city rows mirror the same locality with identical timing
    # (e.g. "м. Нікополь" == "Нікопольська ТГ"), so restricting to hromada avoids
    # that city/hromada double-listing and answers the hromada-granularity question.
    fine = df[df["location_type"] == "hromada"]
    rows = []
    for (ob, title), g in fine.groupby(["queried_oblast_name", "location_title"]):
        hrs = sum((e - s for s, e in merge_union(list(zip(g["start"], g["end"])))),
                  pd.Timedelta(0)).total_seconds() / 3600.0
        rows.append({"oblast": ob, "location": title, "hours": hrs})
    res = pd.DataFrame(rows).sort_values("hours", ascending=False)
    top = res.head(15)[::-1]
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.barh(top["location"], top["hours"], color="#9467bd")
    ax.set_title("Top 15 hromadas by hours under alert — last month")
    ax.set_xlabel("hours under alert")
    fig.tight_layout()
    fig.savefig(OUTPUTS / "aiu_top_hromadas.png", dpi=110)
    plt.close(fig)
    return res


def alert_types(df):
    overall = df["alert_type"].value_counts()
    frontline = df[df["queried_oblast_name"].isin(FRONTLINE)]["alert_type"].value_counts()
    fig, ax = plt.subplots(figsize=(8, 4.5))
    types = sorted(set(overall.index) | set(frontline.index))
    x = range(len(types))
    ax.bar([i - 0.2 for i in x], [overall.get(t, 0) for t in types], width=0.4,
           label="all Ukraine", color="#1f77b4")
    ax.bar([i + 0.2 for i in x], [frontline.get(t, 0) for t in types], width=0.4,
           label="frontline", color="#d62728")
    ax.set_xticks(list(x))
    ax.set_xticklabels(types, rotation=20, ha="right")
    ax.set_ylabel("alert rows")
    ax.set_title("Alert-type mix — last month")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUTPUTS / "aiu_alert_types.png", dpi=110)
    plt.close(fig)
    return overall


def main():
    ensure_dirs()
    if not SRC.exists():
        raise SystemExit(f"{SRC} not found — run `python src/alerts_fetch.py` first.")
    df, ep, win_start, win_end = load_episodes()
    print(f"[analysis] window {win_start.date()} .. {win_end.date()} | "
          f"{len(ep)} merged episodes across {ep['oblast'].nunique()} oblasts")
    print(f"[analysis] episode duration (h): median={ep['hours'].median():.2f} "
          f"p90={ep['hours'].quantile(.9):.2f} max={ep['hours'].max():.2f}")

    s_hours, peaks = daily_timeline(ep, win_start, win_end)
    print("\nTop 3 peak days (oblast-hours under alert):")
    for d, h in peaks.items():
        print(f"  {d}: {h:.0f} oblast-hours")

    hour_of_day(ep)
    hromadas = top_hromadas(df)
    print("\nTop 8 hromada/city locations by hours under alert:")
    print(hromadas.head(8).to_string(index=False))
    types = alert_types(df)
    print("\nAlert-type mix (all Ukraine):")
    print(types.to_string())
    print("\n[analysis] wrote 4 figures to outputs/")


if __name__ == "__main__":
    main()
