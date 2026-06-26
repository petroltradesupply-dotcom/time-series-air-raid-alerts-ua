"""Download the air-raid-alert dataset.

Idempotent: if the raw CSV already exists, it is reused. If the download fails
(no network), the pipeline can fall back to the small vendored sample CSV.
"""
import sys
import urllib.request

from config import RAW_CSV, DATA_URL, ensure_dirs


def download(force: bool = False) -> bool:
    ensure_dirs()
    if RAW_CSV.exists() and not force:
        print(f"[download] already present: {RAW_CSV} "
              f"({RAW_CSV.stat().st_size / 1e6:.1f} MB)")
        return True
    print(f"[download] fetching {DATA_URL}")
    try:
        urllib.request.urlretrieve(DATA_URL, RAW_CSV)
        print(f"[download] saved {RAW_CSV} ({RAW_CSV.stat().st_size / 1e6:.1f} MB)")
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[download] FAILED: {exc}", file=sys.stderr)
        print("[download] fall back to the vendored sample CSV (see preprocess).",
              file=sys.stderr)
        return False


if __name__ == "__main__":
    download(force="--force" in sys.argv)
