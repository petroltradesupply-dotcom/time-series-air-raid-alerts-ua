"""Forecast models: a seasonal-naive baseline and a fixed-order SARIMA.

Both return non-negative forecasts (alert-hours can't be negative). SARIMA is
wrapped so that a fit failure on any series degrades gracefully to the baseline
instead of crashing the run.
"""
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.statespace.sarimax import SARIMAX

from config import SARIMA_ORDER, SARIMA_SEASONAL_ORDER, TRAIN_WINDOW_DAYS

SEASON = 7


def seasonal_naive_forecast(train: pd.Series, horizon: int) -> np.ndarray:
    """Predict each future day as the same weekday one week earlier."""
    last_week = np.asarray(train.values[-SEASON:], dtype=float)
    reps = int(np.ceil(horizon / SEASON))
    fc = np.tile(last_week, reps)[:horizon]
    return np.clip(fc, 0, None)


def sarima_forecast(train: pd.Series, horizon: int):
    """Fixed-order SARIMA on a recent window. Returns (forecast, used_sarima)."""
    window = train.iloc[-TRAIN_WINDOW_DAYS:] if len(train) > TRAIN_WINDOW_DAYS else train
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            res = SARIMAX(
                np.asarray(window.values, dtype=float),
                order=SARIMA_ORDER,
                seasonal_order=SARIMA_SEASONAL_ORDER,
                enforce_stationarity=False,
                enforce_invertibility=False,
            ).fit(disp=False)
            fc = np.asarray(res.forecast(steps=horizon), dtype=float)
        if not np.all(np.isfinite(fc)):
            raise ValueError("non-finite forecast")
        return np.clip(fc, 0, None), True
    except Exception as exc:  # noqa: BLE001
        print(f"      [sarima] fit failed ({type(exc).__name__}: {exc}); "
              f"falling back to baseline")
        return seasonal_naive_forecast(train, horizon), False
