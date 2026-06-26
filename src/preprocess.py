"""Turn the raw alert event log into a clean daily time series.

Core idea (granularity-robust): for each (oblast, day) we measure the *hours the
oblast was under alert* by taking the UNION of all alert intervals (oblast/raion/
hromada rolled up to the oblast), so the 2025 shift from oblast- to raion-level
recording does not inflate the signal. Intervals are clipped to <= 24h and split
at Kyiv-time midnight before the union.

Output: data/processed/daily_alert_hours.csv with columns
    date, oblast, alert_hours, any_alert
"""
from collections import defaultdict

import pandas as pd

from config import (
    RAW_CSV, SAMPLE_CSV, PROCESSED_CSV, OBLASTS, TIMEZONE,
    MAX_ALERT_HOURS, ensure_dirs,
)


def load_raw() -> pd.DataFrame:
    path = RAW_CSV if RAW_CSV.exists() else SAMPLE_CSV
    if not path.exists():
        raise FileNotFoundError(
            "No data found. Run `python src/download_data.py` or provide the "
            f"vendored sample at {SAMPLE_CSV}."
        )
    print(f"[preprocess] loading {path.name}")
    df = pd.read_csv(path, usecols=["oblast", "started_at", "finished_at"])
    return df


def clean(df: pd.DataFrame) -> pd.DataFrame:
    df = df[df["oblast"].isin(OBLASTS)].copy()
    df["start"] = pd.to_datetime(df["started_at"], utc=True).dt.tz_convert(TIMEZONE)
    df["end"] = pd.to_datetime(df["finished_at"], utc=True).dt.tz_convert(TIMEZONE)

    n0 = len(df)
    df = df[df["end"] > df["start"]]                      # drop zero/negative
    cap = pd.Timedelta(hours=MAX_ALERT_HOURS)
    too_long = (df["end"] - df["start"]) > cap            # clip broken finished_at
    df.loc[too_long, "end"] = df.loc[too_long, "start"] + cap
    print(f"[preprocess] {n0} rows -> {len(df)} after cleaning "
          f"({int(too_long.sum())} durations clipped to {MAX_ALERT_HOURS:.0f}h)")
    return df[["oblast", "start", "end"]]


def _union_hours(intervals) -> float:
    """Total hours covered by the union of (start, end) intervals within one day."""
    intervals.sort()
    total = 0.0
    cs, ce = intervals[0]
    for s, e in intervals[1:]:
        if s <= ce:                       # overlap/adjacent -> extend
            if e > ce:
                ce = e
        else:
            total += (ce - cs).total_seconds()
            cs, ce = s, e
    total += (ce - cs).total_seconds()
    return min(total / 3600.0, MAX_ALERT_HOURS)


def _next_local_midnight(day):
    """Next local-midnight strictly after `day`, DST-safe and always advancing.

    Adding +25h (not +24h) guarantees we cross into the next calendar day even on the
    25-hour fall-back DST night; `.normalize()` snaps back to local midnight. A plain +24h
    can normalize onto the same day on that night and hang the caller in an infinite loop.
    The guard is a belt-and-suspenders guarantee of forward progress.
    """
    nxt = (day + pd.Timedelta(hours=25)).normalize()
    if nxt <= day:                       # must never fail to advance
        nxt = day + pd.Timedelta(days=1)
    return nxt


def _split_by_day(start, end):
    """Yield (day_date, seg_start, seg_end) splitting an interval at local (Kyiv) midnight."""
    day = start.normalize()
    while day <= end:
        next_day = _next_local_midnight(day)
        seg_start = max(start, day)
        seg_end = min(end, next_day)
        if seg_end > seg_start:
            yield day.date(), seg_start, seg_end
        day = next_day


def build_daily(df: pd.DataFrame) -> pd.DataFrame:
    # common calendar range across all oblasts, so series stay aligned and
    # trailing/leading days with no alert are kept as legitimate zeros
    # tz-naive day index (series keys are plain dates) so reindex matches
    global_start = df["start"].min().normalize().tz_localize(None)
    global_end = df["end"].max().normalize().tz_localize(None)
    full = pd.date_range(global_start, global_end, freq="D")

    frames = []
    for oblast, g in df.groupby("oblast"):
        per_day = defaultdict(list)
        for s, e in zip(g["start"], g["end"]):
            for d, ss, ee in _split_by_day(s, e):
                per_day[d].append((ss, ee))
        series = {d: _union_hours(iv) for d, iv in per_day.items()}
        s = pd.Series(series, name="alert_hours").sort_index()
        s.index = pd.to_datetime(s.index)
        # a day with no alert = 0 hours (legitimate, not missing)
        s = s.reindex(full, fill_value=0.0)
        out = s.to_frame()
        out["oblast"] = oblast
        out["any_alert"] = (out["alert_hours"] > 0).astype(int)
        out.index.name = "date"
        frames.append(out.reset_index())

    result = pd.concat(frames, ignore_index=True)
    # drop the final (partial) calendar day: dataset is updated daily, last day is incomplete
    last_day = result["date"].max()
    result = result[result["date"] < last_day]
    return result[["date", "oblast", "alert_hours", "any_alert"]]


def preprocess() -> pd.DataFrame:
    ensure_dirs()
    daily = build_daily(clean(load_raw()))
    daily.to_csv(PROCESSED_CSV, index=False)
    print(f"[preprocess] wrote {PROCESSED_CSV}  ({len(daily)} rows)")
    for oblast, g in daily.groupby("oblast"):
        print(f"  {oblast:<20} days={len(g):4d}  "
              f"mean={g['alert_hours'].mean():5.2f}h/day  "
              f"alert-days={int(g['any_alert'].sum()):4d}  "
              f"range {g['date'].min().date()}..{g['date'].max().date()}")
    return daily


if __name__ == "__main__":
    preprocess()
