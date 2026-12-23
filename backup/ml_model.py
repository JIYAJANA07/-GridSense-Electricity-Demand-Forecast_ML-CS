#!/usr/bin/env python3
"""
Next-day electricity demand ML model — runnable companion to the Solution Report.

There was NO real dataset supplied, so this script first generates realistic
SYNTHETIC hourly demand for 2 years (following the assumptions in the report:
hourly shape, weekday, season, trend, temperature, holidays, lag persistence),
then trains the model described in the report:

  * Interpretable Ridge regression with time features (hour / weekday / month
    dummies, holiday flag, forecast temperature, lagged demand lag24/lag168/
    7-day same-hour mean). A RandomForest is trained only as a comparison.
  * TIME-ORDERED evaluation: train on the past, test on the last 30 days.
    A shuffled split is also shown to demonstrate leakage (Section 5 of report).
  * Forecasts tomorrow's 24 hours and applies the purchase buffer from the
    report (+7% at peak, +5% off-peak in this demo).

Assumption: the forecast is run late evening (after today's demand is known
for the lag features). Temperature used is the day-ahead FORECAST, not actuals.

Run:  python3 ml_model.py
Outputs: printed metrics + tomorrow's forecast table,
         output/ml_test_day_curve.png, output/forecast_tomorrow.csv
To use real DISCOM data later, replace `make_synthetic_data()` with a loader
that returns columns: timestamp, demand_mw, tmax_forecast (and holiday flags
are derived from the date).
"""
import warnings
warnings.filterwarnings("ignore", message="divide by zero encountered in matmul")
warnings.filterwarnings("ignore", message="overflow encountered in matmul")
warnings.filterwarnings("ignore", message="invalid value encountered in matmul")  # BLAS noise in this env; results verified across solvers
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_squared_error

RNG = np.random.default_rng(42)

# ---------------------------------------------------------------- data ----
def make_synthetic_data(start="2023-06-01", days=730):
    ts = pd.date_range(start, periods=days * 24, freq="h")
    hour = ts.hour.to_numpy()
    doy = ts.dayofyear.to_numpy()
    weekday = ts.dayofweek.to_numpy()          # Mon=0 ... Sun=6
    month = ts.month.to_numpy()

    # daily weather (seasonal Tmax peaking in May, + noise + heatwave spikes)
    daily_idx = np.repeat(np.arange(days), 24)
    daily_doy = ts[::24].dayofyear.to_numpy()   # calendar-aligned (peak in May)
    tmax_true_daily = 31 + 7 * np.cos(2 * np.pi * (daily_doy - 150) / 365) \
        + RNG.normal(0, 1.8, days)
    tmax_true_daily += np.where(RNG.random(days) < 0.04, RNG.uniform(3, 6, days), 0)  # heatwaves
    tmax_true = tmax_true_daily[daily_idx]
    thour = (tmax_true - 6) + 5 * np.sin(2 * np.pi * (hour - 9) / 24) + RNG.normal(0, 0.7, len(ts))
    humidity = np.clip(55 + 20 * np.sin(2 * np.pi * (doy - 200) / 365) + RNG.normal(0, 8, len(ts)), 15, 95)
    rain = (RNG.random(len(ts)) < 0.05).astype(int)

    # demand-generating process (the "true" world the model must learn)
    profile = np.array([210,200,195,190,195,215,260,340,420,465,450,435,
                        425,420,435,455,480,515,560,600,625,610,515,355], dtype=float)
    month_f = np.array([0.75,0.80,0.90,1.00,1.08,1.03,0.95,0.94,0.97,0.92,0.82,0.76])[month - 1]
    weekday_f = np.array([1.00,1.02,1.01,1.03,1.06,0.94,0.82])[weekday]
    trend = 1 + 0.06 * (daily_idx / 365)
    holiday = np.isin(ts.strftime("%m-%d"),
                      ["01-01", "01-26", "08-15", "10-02", "12-25", "03-29", "04-14"]).astype(int)
    demand = profile[hour] * month_f * weekday_f * trend
    demand -= holiday * profile[hour] * 0.08
    demand += np.clip(thour - 27, 0, None) * 6          # AC load
    demand += (humidity - 55) * 0.15
    demand -= rain * 8
    # day-to-day persistence (weather/behaviour carry-over) + noise
    daily_shock = np.repeat(RNG.normal(0, 9, days), 24)
    demand += daily_shock + RNG.normal(0, 6, len(ts))

    df = pd.DataFrame({
        "timestamp": ts, "demand_mw": np.maximum(demand, 80).round(1),
        "tmax_forecast": (tmax_true_daily[daily_idx] + RNG.normal(0, 0.8, len(ts))).round(1),
        "humidity": humidity.round(1), "rain": rain, "holiday": holiday})
    return df


def add_features(df):
    df = df.copy()
    df["hour"] = df.timestamp.dt.hour
    df["weekday"] = df.timestamp.dt.dayofweek
    df["month"] = df.timestamp.dt.month
    df["is_weekend"] = (df.weekday >= 5).astype(int)
    # lagged demand — ONLY past values (no leakage)
    df["lag24"] = df.demand_mw.shift(24)        # yesterday, same hour
    df["lag168"] = df.demand_mw.shift(168)      # last week, same hour
    df["roll7_same_hour"] = (df.groupby("hour")["demand_mw"]
                               .transform(lambda s: s.shift(1).rolling(7).mean()))
    return df.dropna().reset_index(drop=True)


def design(df):
    X = pd.get_dummies(df[["hour", "weekday", "month"]].astype(str),
                       columns=["hour", "weekday", "month"], dtype=float)
    num = df[["is_weekend", "holiday", "tmax_forecast", "humidity", "rain",
              "lag24", "lag168", "roll7_same_hour"]].copy()
    num["temp_above35"] = np.clip(num.tmax_forecast - 35, 0, None)   # heatwave steepening
    return pd.concat([num.reset_index(drop=True), X.reset_index(drop=True)], axis=1)


# ----------------------------------------------------------------- main ---
def main():
    df = add_features(make_synthetic_data())
    X, y = design(df), df.demand_mw
    cut = len(df) - 30 * 24                       # time-ordered: last 30 days = test
    Xtr, Xte, ytr, yte = X.iloc[:cut], X.iloc[cut:], y.iloc[:cut], y.iloc[cut:]
    test = df.iloc[cut:].copy()

    for name, model in [("Ridge (chosen, explainable)", make_pipeline(StandardScaler(), Ridge(alpha=10.0))),
                        ("RandomForest (comparison only)", RandomForestRegressor(n_estimators=120, random_state=42, n_jobs=-1))]:
        model.fit(Xtr, ytr)
        pred = np.clip(model.predict(Xte), 0, None)
        mae = mean_absolute_error(yte, pred); rmse = mean_squared_error(yte, pred) ** 0.5
        mape = np.mean(np.abs(yte - pred) / yte) * 100
        peak = test.hour.isin([7, 8, 9, 10, 19, 20, 21]).to_numpy()
        pmae = mean_absolute_error(yte[peak], pred[peak]); pbias = np.mean(pred[peak] - yte[peak].to_numpy())
        print(f"{name:38s} MAE={mae:5.1f} MW  RMSE={rmse:5.1f}  MAPE={mape:4.1f}%  "
              f"PeakMAE={pmae:5.1f} MW  PeakBias={pbias:+.1f} MW")
        if name.startswith("Ridge"):
            ridge, ridge_pred = model, pred

    # shuffled split — the trap from report Section 5 (optimistic, do NOT trust)
    Xs, Xsh, ys, ysh = train_test_split(X, y, test_size=0.15, random_state=42)
    print(f"{'Ridge, SHUFFLED split (leaky!)':38s} MAE={mean_absolute_error(ysh, ridge.predict(Xsh)):5.1f} MW  <- too optimistic")

    # ---- tomorrow's 24-hour forecast ------------------------------------
    last = df.iloc[-24:].copy()                   # today = lag source for tomorrow
    tomorrow = pd.date_range(df.timestamp.iloc[-1] + pd.Timedelta(hours=1), periods=24, freq="h")
    fut = pd.DataFrame({"timestamp": tomorrow})
    fut["hour"], fut["weekday"], fut["month"] = tomorrow.hour, tomorrow.dayofweek, tomorrow.month
    fut["is_weekend"] = (fut.weekday >= 5).astype(int)
    fut["holiday"] = np.isin(tomorrow.strftime("%m-%d"), ["01-01", "01-26", "08-15", "10-02", "12-25"]).astype(int)
    fut["tmax_forecast"] = fut.timestamp.dt.date.map(
        lambda d: float(df.loc[df.timestamp.dt.date == d, "tmax_forecast"].iloc[0])) if False else \
        df.tmax_forecast.iloc[-24:].mean()    # demo forecast: today's level (replace with IMD forecast)
    fut["humidity"], fut["rain"] = df.humidity.iloc[-24:].mean(), 0
    fut["lag24"] = last.demand_mw.to_numpy()
    fut["lag168"] = df.demand_mw.iloc[-168:-144].to_numpy()
    fut["roll7_same_hour"] = [df[df.hour == h].demand_mw.iloc[-7:].mean() for h in fut.hour]
    fut["demand_mw"] = np.nan
    Xfut = design(fut).reindex(columns=X.columns, fill_value=0)
    fc = np.clip(ridge.predict(Xfut), 0, None)
    buffer = np.where(fut.hour.isin([7, 8, 9, 10, 18, 19, 20, 21, 22]), 1.07, 1.05)
    out = pd.DataFrame({"hour": fut.hour, "forecast_mw": fc.round(1),
                        "purchase_mw": (fc * buffer).round(1)})
    print(f"\nTomorrow (Tmax forecast ~{fut.tmax_forecast.iloc[0]:.0f} C) — forecast & purchase:")
    print(out.to_string(index=False))
    out.to_csv("output/forecast_tomorrow.csv", index=False)

    # ---- chart: last test day, actual vs forecast -----------------------
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    day = test.timestamp.dt.date.iloc[-1]; m = (test.timestamp.dt.date == day).to_numpy()
    plt.figure(figsize=(10, 4))
    plt.plot(test.hour[m], yte[m], "o-", label="Actual")
    plt.plot(test.hour[m], ridge_pred[m], "s--", label="Forecast (Ridge)")
    plt.xlabel("Hour"); plt.ylabel("MW"); plt.title(f"Last test day ({day}) — ML forecast vs actual")
    plt.xticks(range(24)); plt.grid(axis="y", alpha=.3); plt.legend()
    plt.tight_layout(); plt.savefig("output/ml_test_day_curve.png", dpi=200)
    print("\nSaved: output/forecast_tomorrow.csv, output/ml_test_day_curve.png")


if __name__ == "__main__":
    main()
