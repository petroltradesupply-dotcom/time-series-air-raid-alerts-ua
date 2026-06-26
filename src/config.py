"""Shared configuration for the air-raid-alert time-series pipeline."""
from pathlib import Path

# --- paths ---
ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
OUTPUTS = ROOT / "outputs"

RAW_CSV = DATA_RAW / "official_data_en.csv"
SAMPLE_CSV = DATA_RAW / "sample_official_data_en.csv"  # vendored fallback (committed)
PROCESSED_CSV = DATA_PROCESSED / "daily_alert_hours.csv"

DATA_URL = (
    "https://raw.githubusercontent.com/Vadimkin/"
    "ukrainian-air-raid-sirens-dataset/main/datasets/official_data_en.csv"
)

# --- scope ---
# Three contrasting oblasts: rear / capital / frontline.
OBLASTS = ["Lvivska oblast", "Kyivska oblast", "Kharkivska oblast"]

TIMEZONE = "Europe/Kyiv"

# --- modeling ---
MAX_ALERT_HOURS = 24.0        # clip broken finished_at and cap daily total
TEST_DAYS = 14                # held-out horizon
FORECAST_DAYS = 14            # forward forecast horizon
TRAIN_WINDOW_DAYS = 365       # recent window to fit on (regime shifts break old data)
SARIMA_ORDER = (1, 0, 1)
SARIMA_SEASONAL_ORDER = (1, 0, 0, 7)   # weekly seasonality


def ensure_dirs():
    for d in (DATA_RAW, DATA_PROCESSED, OUTPUTS):
        d.mkdir(parents=True, exist_ok=True)
