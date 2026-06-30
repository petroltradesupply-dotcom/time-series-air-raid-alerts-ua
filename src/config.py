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
# Forecast covers all 25 oblasts common to both sources (Vadimkin ∩ alerts.in.ua).
OBLASTS = [
    "Cherkaska oblast", "Chernihivska oblast", "Chernivetska oblast",
    "Dnipropetrovska oblast", "Donetska oblast", "Ivano-Frankivska oblast",
    "Kharkivska oblast", "Khersonska oblast", "Khmelnytska oblast",
    "Kirovohradska oblast", "Kyiv City", "Kyivska oblast", "Luhanska oblast",
    "Lvivska oblast", "Mykolaivska oblast", "Odeska oblast", "Poltavska oblast",
    "Rivnenska oblast", "Sumska oblast", "Ternopilska oblast", "Vinnytska oblast",
    "Volynska oblast", "Zakarpatska oblast", "Zaporizka oblast", "Zhytomyrska oblast",
]

# Three contrasting oblasts used for the detailed line/forecast charts
# (25 lines would be unreadable; metrics/forecasts still cover all OBLASTS).
REPRESENTATIVE = ["Lvivska oblast", "Kyivska oblast", "Kharkivska oblast"]

# Vadimkin (EN) -> alerts.in.ua (UA) oblast names, for the history↔fresh splice.
OBLAST_UA = {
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
