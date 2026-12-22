"""Four-week forecast of night orders.

Only eight weeks of night history exist, so the candidates are deliberately simple.
They are compared on a hold-out (fit on weeks 9-14, predict weeks 15-16) and the
one with the lowest daily error is used.
"""
import numpy as np
import pandas as pd

from . import config as C

HORIZON_DAYS = 28


def daily_night_orders(delivered, city=None):
    night = delivered[delivered["is_night"] & delivered["since_launch"]]
    if city:
        night = night[night["city"] == city]
    days = pd.date_range(C.LAUNCH, C.DATA_END)
    return night.groupby("order_date").size().reindex(days, fill_value=0).astype(float)


def _weekday_mean(history, future, weeks):
    recent = history.iloc[-7 * weeks:]
    profile = recent.groupby(recent.index.dayofweek).mean()
    return profile.loc[future.dayofweek].to_numpy()


def _trend_weekday(history, future):
    t = np.arange(len(history))
    dummies = np.eye(7)[history.index.dayofweek]
    beta = np.linalg.lstsq(np.column_stack([t, dummies]), history.to_numpy(), rcond=None)[0]
    t_new = np.arange(len(history), len(history) + len(future))
    return np.column_stack([t_new, np.eye(7)[future.dayofweek]]) @ beta


METHODS = {
    "Repeat last week": lambda h, f: _weekday_mean(h, f, 1),
    "Weekday average, last 4 weeks": lambda h, f: _weekday_mean(h, f, 4),
    "Linear trend + weekday": _trend_weekday,
}


def backtest(series, holdout_days=14):
    train, test = series.iloc[:-holdout_days], series.iloc[-holdout_days:]
    rows = []
    for name, method in METHODS.items():
        error = test.to_numpy() - method(train, test.index)
        rows.append({"method": name, "daily_mae": np.abs(error).mean(),
                     "daily_rmse": np.sqrt((error ** 2).mean()),
                     "mape_pct": 100 * (np.abs(error) / test.to_numpy()).mean()})
    return pd.DataFrame(rows).sort_values("daily_mae").reset_index(drop=True)


def forecast(series):
    """Return (weekly forecast, backtest table, chosen method)."""
    scores = backtest(series)
    best = scores.loc[0, "method"]
    future = pd.date_range(series.index[-1] + pd.Timedelta(days=1), periods=HORIZON_DAYS)
    daily = pd.Series(METHODS[best](series, future), index=future)
    weekly = daily.groupby(np.arange(HORIZON_DAYS) // 7).sum()
    # Approximate 95% range: daily hold-out error accumulated over seven days
    half = 1.96 * scores.loc[0, "daily_rmse"] * np.sqrt(7)
    out = pd.DataFrame({"week": range(17, 21),
                        "week_start": future[::7].date,
                        "forecast_orders": weekly.round().to_numpy(),
                        "low": np.clip(weekly - half, 0, None).round().to_numpy(),
                        "high": (weekly + half).round().to_numpy()})
    return out, scores, best
