"""GridSense • fixed synthetic case study, issued at 18:00 local time."""
import json
import os
import tempfile
from pathlib import Path
from contextlib import contextmanager
import fcntl

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
os.environ.setdefault("MPLCONFIGDIR", str(ROOT / ".mplcache"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_error, mean_squared_error


# ---------------------------------------------------------------- data ----
HOLIDAYS = ["01-01", "01-26", "08-15", "10-02", "12-25", "03-29", "04-14"]

def make_synthetic_data(start="2023-06-01", days=730):
    RNG = np.random.default_rng(42)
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
                      HOLIDAYS).astype(int)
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

PEAK = [7,8,9,10,18,19,20,21,22]
BUFFERS = {"peak":7, "off":5}
KEYS = ["MAE","RMSE","MAPE","Peak MAE","Peak Bias"]
MODELS = ["Ridge","Random Forest","Shuffled Ridge"]


def features(raw):
    # Reindex before shifting so a missing sensor row cannot move a lag.
    df = raw.set_index("timestamp").asfreq("h").copy()
    df["hour"], df["weekday"], df["month"] = df.index.hour, df.index.weekday, df.index.month
    df["is_weekend"] = (df.weekday >= 5).astype(int)
    demand = df.demand_mw.where(df.demand_mw > 0)
    recent = demand.shift(24).where(df.hour < 18, demand.shift(48))
    mean = recent.groupby(df.hour).transform(lambda s: s.rolling(7,min_periods=1).mean())
    weekly = demand.shift(168)
    df["history"] = mean.fillna(weekly).fillna(demand.shift(336))
    df["recent"] = recent.fillna(df.history)
    df["weekly"] = weekly.fillna(df.history)
    # Only synthetic day-ahead forecasts, never measured target weather.
    df["tmax_forecast"] = df.tmax_forecast.fillna(df.tmax_forecast.shift(24).ffill()).fillna(31)
    df["heat"] = (df.tmax_forecast - 35).clip(lower=0)
    df["holiday"] = df.holiday.fillna(0)
    return df.iloc[192:].reset_index()


def design(df):
    x = df[["holiday","is_weekend","tmax_forecast","heat","recent","weekly","history"]].copy()
    for col,start,n in [("hour",0,24),("weekday",0,7),("month",1,12)]:
        for k in range(start,start+n):
            x[f"{col}_{k}"] = (df[col] == k).astype(float)
    return x


def ridge():
    return make_pipeline(StandardScaler(), Ridge(alpha=10))


def score(actual,pred,hours):
    y = np.asarray(actual)
    e = np.asarray(pred)-y
    p = np.isin(hours,PEAK)
    return dict(zip(KEYS,map(float,[mean_absolute_error(y,pred),mean_squared_error(y,pred)**.5,
        np.mean(abs(e)/y)*100,abs(e[p]).mean(),e[p].mean()])))


def predict_day(model,day):
    baseline = day.weekly.to_numpy()
    if not np.isfinite(baseline).all():
        raise ValueError("Insufficient historical demand")
    try:
        pred = model.predict(design(day))
        if pred.shape != (24,) or not np.isfinite(pred).all() or (pred<0).any():
            raise ValueError("Invalid predictions")
        return pred,"Ridge"
    except Exception:
        return baseline,"Historical fallback"


def chart(day,path):
    fig,ax = plt.subplots(figsize=(11,4.8))
    ax.axvspan(6.5,10.5,color="#e5efde",label="Peak windows")
    ax.axvspan(17.5,22.5,color="#e5efde")
    for col,label,color,style,dx,dy in [
        ("actual_mw","Synthetic actual","#1965b0","o-",-105,32),
        ("predicted_mw","Ridge prediction","#d56612","s--",24,14)]:
        y = day[col]
        ax.plot(day.hour,y,style,color=color,label=label,ms=4)
        i = y.idxmax()
        ax.annotate(f"{y[i]:.1f} MW",(i,y[i]),xytext=(dx if i>5 else 10,dy),
                    textcoords="offset points",color=color,arrowprops=dict(arrowstyle="->",color=color))
    ax.set(xticks=range(24),xlabel="Hour of day",ylabel="Electricity demand (MW)",
           title=f"Hourly demand  |  {day.date.iloc[0]}  •  Final test day",xlim=(-.5,23.8))
    ax.set_ylim(top=day[["actual_mw","predicted_mw"]].max().max()*1.25)
    ax.grid(alpha=.22)
    ax.legend(loc="upper left")
    fig.tight_layout()
    fig.savefig(path,dpi=180)
    plt.close(fig)


def run(folder):
    raw = make_synthetic_data()
    future = pd.date_range(raw.timestamp.iloc[-1]+pd.Timedelta(hours=1),periods=24,freq="h")
    # Same fixed calendar as the generator. No future demand is generated.
    tomorrow = pd.DataFrame({"timestamp":future,"holiday":np.isin(future.strftime("%m-%d"),HOLIDAYS).astype(int),
                             "tmax_forecast":raw.tmax_forecast.iloc[-24:-6].mean()})
    all_rows = features(pd.concat([raw,tomorrow],ignore_index=True))
    df,day = all_rows.iloc[:-24],all_rows.iloc[-24:]
    x,y = design(df),df.demand_mw
    test = np.arange(len(df)-720,len(df))
    train = np.arange(test[0]-6)  # embargo the last six labels before first test day
    shuffled = train_test_split(np.arange(len(df)),test_size=720,random_state=42)
    main = ridge()
    results = {}
    for name,model,(tr,te) in zip(MODELS,[main,RandomForestRegressor(n_estimators=120,random_state=42,n_jobs=4),ridge()],
                                  [(train,test),(train,test),shuffled]):
        model.fit(x.iloc[tr],y.iloc[tr])
        pred = model.predict(x.iloc[te])
        results[name] = score(y.iloc[te],pred,df.hour.iloc[te])
        if model is main:
            last = pd.DataFrame(dict(date=str(df.timestamp.iloc[-1].date()),hour=range(24),
                        actual_mw=y.iloc[-24:].to_numpy(),predicted_mw=pred[-24:].round(3)))
    forecast,source = predict_day(main,day)
    out = pd.DataFrame(dict(date=str(future[0].date()),hour=range(24),forecast_mw=forecast.round(1)))
    out["buffer_pct"] = np.where(out.hour.isin(PEAK),BUFFERS["peak"],BUFFERS["off"])
    out["purchase_mw"] = (out.forecast_mw*(1+out.buffer_pct/100)).round(3)
    out["source"] = source
    out.to_csv(folder/"forecast_tomorrow.csv",index=False)
    last.to_csv(folder/"test_day_predictions.csv",index=False)
    (folder/"metrics.json").write_text(json.dumps(results,indent=2,allow_nan=False))
    chart(last,folder/"ml_test_day_curve.png")
    return results


@contextmanager
def locked():
    OUT.mkdir(exist_ok=True)
    with (OUT/".run.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def read_outputs(folder):
    f = pd.read_csv(folder/"forecast_tomorrow.csv")
    d = pd.read_csv(folder/"test_day_predictions.csv")
    metrics = json.loads((folder/"metrics.json").read_text())
    for frame,cols in [(f,["forecast_mw","purchase_mw"]),(d,["actual_mw","predicted_mw"])]:
        if (frame.hour.tolist()!=list(range(24)) or frame.date.nunique(dropna=False)!=1
            or not np.isfinite(frame[cols]).all().all() or (frame[cols]<0).any().any()):
            raise ValueError("Invalid hourly data")
    pct = np.where(f.hour.isin(PEAK),BUFFERS["peak"],BUFFERS["off"])
    if (not np.array_equal(f.buffer_pct,pct) or
        not np.allclose(f.purchase_mw,f.forecast_mw*(1+pct/100),rtol=0,atol=1e-8)
        or pd.Timestamp(f.date[0])-pd.Timestamp(d.date[0])!=pd.Timedelta(days=1)
        or not f.source.isin(["Ridge","Historical fallback"]).all() or f.source.nunique()!=1):
        raise ValueError("Inconsistent forecast")
    for name in MODELS:
        for k in KEYS:
            v = metrics[name][k]
            if not np.isfinite(v) or (k!="Peak Bias" and v<0):
                raise ValueError("Invalid metric")
    return dict(forecast=f.to_dict("records"),test=d.to_dict("records"),metrics=metrics,
                buffers=BUFFERS,peaks=PEAK)


def generate():
    with locked(), tempfile.TemporaryDirectory(dir=OUT) as tmp:
        folder = Path(tmp)
        run(folder)
        data = read_outputs(folder)
        for path in folder.iterdir():
            path.replace(OUT/path.name)
        return data


if __name__ == "__main__":
    data = generate()
    print(json.dumps(data["metrics"],indent=2))
    print(pd.DataFrame(data["forecast"]).to_string(index=False))
