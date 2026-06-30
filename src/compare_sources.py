"""Cross-check: do Vadimkin and alerts.in.ua agree over the last 7 days?

For each oblast we compute hours under alert (oblast-level UNION of all intervals,
clipped to the window) from BOTH sources and compare. This validates whether the
two-layer design is consistent (alerts.in.ua's recent month should mirror Vadimkin).
"""
import pandas as pd

from config import RAW_CSV, DATA_PROCESSED

AIU_CSV = DATA_PROCESSED / "alerts_in_ua_month.csv"
CAP = pd.Timedelta(hours=24)

# Vadimkin (EN) -> alerts.in.ua (UA). 25 common oblasts.
MAP = {
    "Cherkaska oblast": "Черкаська", "Chernihivska oblast": "Чернігівська",
    "Chernivetska oblast": "Чернівецька", "Dnipropetrovska oblast": "Дніпропетровська",
    "Donetska oblast": "Донецька", "Ivano-Frankivska oblast": "Івано-Франківська",
    "Kharkivska oblast": "Харківська", "Khersonska oblast": "Херсонська",
    "Khmelnytska oblast": "Хмельницька", "Kirovohradska oblast": "Кіровоградська",
    "Kyiv City": "м. Київ", "Kyivska oblast": "Київська", "Luhanska oblast": "Луганська",
    "Lvivska oblast": "Львівська", "Mykolaivska oblast": "Миколаївська",
    "Odeska oblast": "Одеська", "Poltavska oblast": "Полтавська",
    "Rivnenska oblast": "Рівненська", "Sumska oblast": "Сумська",
    "Ternopilska oblast": "Тернопільська", "Vinnytska oblast": "Вінницька",
    "Volynska oblast": "Волинська", "Zakarpatska oblast": "Закарпатська",
    "Zaporizka oblast": "Запорізька", "Zhytomyrska oblast": "Житомирська",
}


def union_hours(intervals, win_start, win_end):
    clipped = []
    for s, e in intervals:
        if pd.isna(e):
            e = win_end                      # ongoing alert -> active to window end
        if pd.isna(s) or e <= s:
            continue
        if e - s > CAP:
            e = s + CAP
        s, e = max(s, win_start), min(e, win_end)
        if e > s:
            clipped.append((s, e))
    if not clipped:
        return 0.0
    clipped.sort()
    total = pd.Timedelta(0)
    cs, ce = clipped[0]
    for s, e in clipped[1:]:
        if s <= ce:
            ce = max(ce, e)
        else:
            total += ce - cs
            cs, ce = s, e
    total += ce - cs
    return total.total_seconds() / 3600.0


def main():
    v = pd.read_csv(RAW_CSV, usecols=["oblast", "started_at", "finished_at"])
    v["s"] = pd.to_datetime(v["started_at"], utc=True)
    v["e"] = pd.to_datetime(v["finished_at"], utc=True)
    a = pd.read_csv(AIU_CSV, usecols=["queried_oblast_name", "started_at", "finished_at"])
    a["s"] = pd.to_datetime(a["started_at"], utc=True)
    a["e"] = pd.to_datetime(a["finished_at"], utc=True)

    # window: last 7 days that BOTH sources fully cover
    win_end = min(v["s"].max(), a["s"].max()).floor("h")
    win_start = win_end - pd.Timedelta(days=7)
    print(f"[compare] window {win_start} .. {win_end} (UTC), 7 days, oblast-union hours\n")

    rows = []
    for en, ua in MAP.items():
        vh = union_hours(list(zip(v.loc[v.oblast == en, "s"], v.loc[v.oblast == en, "e"])),
                         win_start, win_end)
        ah = union_hours(list(zip(a.loc[a.queried_oblast_name == ua, "s"],
                                  a.loc[a.queried_oblast_name == ua, "e"])),
                         win_start, win_end)
        rows.append({"oblast": en.replace(" oblast", ""),
                     "vadimkin_h": round(vh, 1), "aiu_h": round(ah, 1),
                     "diff_h": round(ah - vh, 1)})
    res = pd.DataFrame(rows).sort_values("vadimkin_h", ascending=False)
    print(res.to_string(index=False))

    md = res["diff_h"].abs().mean()
    corr = res["vadimkin_h"].corr(res["aiu_h"])
    big = res[res["diff_h"].abs() > 6]
    print(f"\n[compare] mean |diff| = {md:.2f} h/oblast over 7 days (168h max)")
    print(f"[compare] correlation Vadimkin vs alerts.in.ua = {corr:.3f}")
    print(f"[compare] oblasts diverging >6h: {len(big)}")
    if len(big):
        print(big.to_string(index=False))


if __name__ == "__main__":
    main()
