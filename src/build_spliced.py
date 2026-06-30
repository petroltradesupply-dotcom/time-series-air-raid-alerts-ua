"""Build the forecast series by SPLICING two sources:

    Vadimkin [2022 .. cutoff)   +   alerts.in.ua [cutoff .. now]
    └─ deep history ─┘              └─ fresh official last month ─┘

cutoff = (alerts.in.ua max date) - 30 days. The cross-check (src/compare_sources.py)
showed the two sources match at the seam (corr 1.000), so the splice introduces no
discontinuity. Overwrites data/processed/daily_alert_hours.csv (the series the
forecast trains on). Falls back to pure Vadimkin if no alerts.in.ua pull exists.
"""
from collections import defaultdict

import pandas as pd

import preprocess
from preprocess import _split_by_day, _union_hours
from config import (
    OBLASTS, OBLAST_UA, TIMEZONE, MAX_ALERT_HOURS, PROCESSED_CSV, DATA_PROCESSED,
    ensure_dirs,
)

AIU_CSV = DATA_PROCESSED / "alerts_in_ua_month.csv"
UA_NAME = OBLAST_UA
SPLICE_DAYS = 30


def aiu_daily():
    """alerts.in.ua -> daily oblast-union alert-hours for the forecast oblasts."""
    ua2en = {v: k for k, v in UA_NAME.items()}
    df = pd.read_csv(AIU_CSV)
    df = df[df["queried_oblast_name"].isin(ua2en)].copy()
    df["start"] = pd.to_datetime(df["started_at"], utc=True).dt.tz_convert(TIMEZONE)
    df["end"] = pd.to_datetime(df["finished_at"], utc=True).dt.tz_convert(TIMEZONE)
    df["end"] = df["end"].fillna(df["start"].max())          # ongoing -> latest
    df = df[df["end"] > df["start"]]
    cap = pd.Timedelta(hours=MAX_ALERT_HOURS)
    too_long = (df["end"] - df["start"]) > cap
    df.loc[too_long, "end"] = df.loc[too_long, "start"] + cap
    df["oblast"] = df["queried_oblast_name"].map(ua2en)

    frames = []
    for oblast, g in df.groupby("oblast"):
        per_day = defaultdict(list)
        for s, e in zip(g["start"], g["end"]):
            for d, ss, ee in _split_by_day(s, e):
                per_day[d].append((ss, ee))
        s = pd.Series({d: _union_hours(iv) for d, iv in per_day.items()},
                      name="alert_hours")
        s.index = pd.to_datetime(s.index)
        out = s.to_frame()
        out["oblast"] = oblast
        out.index.name = "date"
        frames.append(out.reset_index())
    return pd.concat(frames, ignore_index=True)


def main():
    ensure_dirs()
    preprocess.preprocess()                       # writes Vadimkin daily series
    vad = pd.read_csv(PROCESSED_CSV, parse_dates=["date"])

    if not AIU_CSV.exists():
        print("[splice] no alerts.in.ua pull found -> pure Vadimkin (fallback)")
        return vad

    aiu = aiu_daily()
    aiu_max = aiu["date"].max()                    # common end date for all oblasts
    cutoff = (aiu_max - pd.Timedelta(days=SPLICE_DAYS)).normalize()
    print(f"[splice] cutoff = {cutoff.date()}  "
          f"(Vadimkin < cutoff, alerts.in.ua >= cutoff)")

    parts = []
    for oblast in OBLASTS:
        v_old = vad[(vad["oblast"] == oblast) & (vad["date"] < cutoff)]
        a = aiu[aiu["oblast"] == oblast].set_index("date")
        full = pd.date_range(cutoff, aiu_max, freq="D")
        a_new = a["alert_hours"].reindex(full, fill_value=0.0).rename_axis("date")
        a_new = a_new.reset_index()
        a_new["oblast"] = oblast
        parts.append(v_old[["date", "oblast", "alert_hours"]])
        parts.append(a_new[["date", "oblast", "alert_hours"]])

    res = pd.concat(parts, ignore_index=True)
    res = res[res["date"] < res["date"].max()]    # drop the partial last day
    res["any_alert"] = (res["alert_hours"] > 0).astype(int)
    res = res[["date", "oblast", "alert_hours", "any_alert"]].sort_values(
        ["oblast", "date"])
    res.to_csv(PROCESSED_CSV, index=False)

    print(f"[splice] wrote spliced series to {PROCESSED_CSV}")
    for oblast in OBLASTS:
        g = res[res["oblast"] == oblast]
        n_aiu = int((g["date"] >= cutoff).sum())
        print(f"  {oblast:<18} {len(g)} days "
              f"({len(g) - n_aiu} Vadimkin + {n_aiu} alerts.in.ua)  "
              f"{g['date'].min().date()}..{g['date'].max().date()}")
    return res


if __name__ == "__main__":
    main()
