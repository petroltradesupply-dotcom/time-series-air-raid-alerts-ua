"""Fetch the last month of alert history for ALL Ukraine oblasts from the
alerts.in.ua API and flatten it to a CSV.

Why per-oblast: the history endpoint /v1/regions/{uid}/alerts/month_ago.json
cascades — querying an oblast uid returns the sub-oblast (raion/city/hromada)
alerts inside it. So 27 oblast requests cover the whole country, instead of
hundreds of per-hromada calls. The history endpoint is rate-limited to
2 requests/min, so we sleep between calls and cache each oblast's raw JSON so an
interrupted run resumes instead of restarting.

Token: read from .env (ALERTS_IN_UA_TOKEN) or the environment. NEVER hardcoded,
NEVER printed, NEVER committed (.env is gitignored).

Output: data/processed/alerts_in_ua_month.csv
"""
import csv
import json
import os
import sys
import time
import urllib.error
import urllib.request

from config import ROOT, DATA_RAW, DATA_PROCESSED, ensure_dirs

BASE = "https://api.alerts.in.ua"
PERIOD = "month_ago"
SLEEP_SECONDS = 31          # history limit is 2/min -> 30s; 31 for safety
CACHE_DIR = DATA_RAW / "aiu_cache"
OUT_CSV = DATA_PROCESSED / "alerts_in_ua_month.csv"

# 27 oblast uids (from devs.alerts.in.ua). Names kept for readability/labels.
OBLAST_UIDS = {
    3: "Хмельницька", 4: "Вінницька", 5: "Рівненська", 8: "Волинська",
    9: "Дніпропетровська", 10: "Житомирська", 11: "Закарпатська",
    12: "Запорізька", 13: "Івано-Франківська", 14: "Київська",
    15: "Кіровоградська", 16: "Луганська", 17: "Миколаївська",
    18: "Одеська", 19: "Полтавська", 20: "Сумська", 21: "Тернопільська",
    22: "Харківська", 23: "Херсонська", 24: "Черкаська", 25: "Чернігівська",
    26: "Чернівецька", 27: "Львівська", 28: "Донецька", 29: "АРК",
    30: "м. Севастополь", 31: "м. Київ",
}

FIELDS = [
    "queried_oblast_uid", "queried_oblast_name", "id", "location_title",
    "location_type", "location_uid", "location_oblast", "location_oblast_uid",
    "location_raion", "alert_type", "started_at", "finished_at", "calculated",
]


def load_token():
    tok = os.environ.get("ALERTS_IN_UA_TOKEN")
    if tok:
        return tok.strip()
    env_path = ROOT / ".env"
    if env_path.exists():
        for line in env_path.read_text().splitlines():
            line = line.strip()
            if line.startswith("ALERTS_IN_UA_TOKEN=") and not line.startswith("#"):
                return line.split("=", 1)[1].strip()
    raise SystemExit(
        "No API token. Put ALERTS_IN_UA_TOKEN=<key> in .env or the environment."
    )


def fetch_oblast(uid, token):
    """Return the list of alert dicts for one oblast, using a cache file."""
    cache = CACHE_DIR / f"{uid}.json"
    if cache.exists():
        return json.loads(cache.read_text()).get("alerts", []), True
    url = f"{BASE}/v1/regions/{uid}/alerts/{PERIOD}.json"
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {token}",
        "User-Agent": "ts-air-raid-study/1.0",
    })
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                data = json.load(r)
            cache.write_text(json.dumps(data, ensure_ascii=False))
            return data.get("alerts", []), False
        except urllib.error.HTTPError as e:
            if e.code == 429:                      # rate limited -> back off
                wait = SLEEP_SECONDS * (attempt + 1)
                print(f"  [429] backing off {wait}s", flush=True)
                time.sleep(wait)
                continue
            print(f"  HTTP {e.code} for uid {uid}: "
                  f"{e.read()[:200].decode('utf-8', 'replace')}", flush=True)
            return [], False
        except Exception as e:                     # noqa: BLE001
            print(f"  error uid {uid}: {type(e).__name__} {e}", flush=True)
            time.sleep(SLEEP_SECONDS)
    return [], False


def main():
    ensure_dirs()
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    token = load_token()
    print(f"[aiu] fetching {len(OBLAST_UIDS)} oblasts, period={PERIOD} "
          f"(~{len(OBLAST_UIDS) * SLEEP_SECONDS // 60} min at 2 req/min)", flush=True)

    rows = []
    for i, (uid, name) in enumerate(sorted(OBLAST_UIDS.items()), 1):
        alerts, cached = fetch_oblast(uid, token)
        print(f"[{i:2}/{len(OBLAST_UIDS)}] uid {uid:2} {name:<16} "
              f"alerts={len(alerts):4}{'  (cached)' if cached else ''}", flush=True)
        for a in alerts:
            rows.append({
                "queried_oblast_uid": uid, "queried_oblast_name": name,
                "id": a.get("id"), "location_title": a.get("location_title"),
                "location_type": a.get("location_type"),
                "location_uid": a.get("location_uid"),
                "location_oblast": a.get("location_oblast"),
                "location_oblast_uid": a.get("location_oblast_uid"),
                "location_raion": a.get("location_raion"),
                "alert_type": a.get("alert_type"),
                "started_at": a.get("started_at"),
                "finished_at": a.get("finished_at"),
                "calculated": a.get("calculated"),
            })
        if not cached and i < len(OBLAST_UIDS):
            time.sleep(SLEEP_SECONDS)              # respect 2 req/min

    with open(OUT_CSV, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    print(f"[aiu] wrote {OUT_CSV} ({len(rows)} alert rows from "
          f"{len(OBLAST_UIDS)} oblasts)", flush=True)


if __name__ == "__main__":
    main()
