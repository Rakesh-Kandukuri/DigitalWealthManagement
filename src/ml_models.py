"""
ml_models.py
------------
The ML layer, runnable locally so the demo never depends on cloud. Each model
here has a 1:1 BigQuery ML counterpart in sql/bigquery_ml.sql -- that's your
"scale story" for the judges: prototype in Python, productionise in BQML on the
bank's real warehouse without moving data.

  1) forecast_next_month_spend  <->  BQML ML.FORECAST (ARIMA_PLUS)
  2) segment_customer           <->  BQML CREATE MODEL ... kmeans
  3) (optional) anomaly flags   <->  BQML ML.DETECT_ANOMALIES
"""

from __future__ import annotations
import numpy as np
import pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.cluster import KMeans

from analytics_engine import monthly_frame


# ---------------------------------------------------------------- forecasting
def forecast_next_month_spend(df: pd.DataFrame) -> dict:
    """
    Forecast next month's discretionary spend with a lightweight trend+level
    model (exponential smoothing). Warns the user BEFORE they overspend.
    In production this is ML.FORECAST over a BQML ARIMA_PLUS model.
    """
    mf = monthly_frame(df)
    series = mf.set_index("month")["discretionary"].astype(float)
    if len(series) < 3:
        return {"forecast": float(series.iloc[-1]), "trend": 0.0, "history": series.to_dict()}

    # Holt linear (level + trend) exponential smoothing, hand-rolled (no deps)
    alpha, beta = 0.5, 0.3
    level = series.iloc[0]
    trend = series.iloc[1] - series.iloc[0]
    for y in series.iloc[1:]:
        prev_level = level
        level = alpha * y + (1 - alpha) * (level + trend)
        trend = beta * (level - prev_level) + (1 - beta) * trend
    forecast = level + trend

    return {
        "forecast": round(float(forecast)),
        "trend": round(float(trend)),
        "last_actual": round(float(series.iloc[-1])),
        "avg": round(float(series.mean())),
        "history": {str(k.date()): round(float(v)) for k, v in series.items()},
        "direction": "rising" if trend > 50 else "falling" if trend < -50 else "stable",
    }


# --------------------------------------------------------------- segmentation
# Reference cohort centroids (a bank would learn these from its whole book;
# we hard-code representative personas so a single-user demo still segments).
_PERSONA_LIBRARY = pd.DataFrame([
    # savings_rate, disc_ratio, dti,  emergency_months, cc_interest_norm
    [0.28, 0.18, 0.15, 6.0, 0.0],   # Disciplined Builder
    [0.12, 0.28, 0.30, 2.0, 0.2],   # Getting-By Saver
    [-0.02, 0.34, 0.35, 1.2, 0.4],  # Stretched Spender
    [-0.15, 0.42, 0.52, 0.5, 0.8],  # Over-Leveraged / At-Risk
    [0.35, 0.22, 0.10, 9.0, 0.0],   # Wealth Accumulator
], columns=["savings_rate", "disc_ratio", "dti", "emergency_months", "cc_norm"])

_SEGMENT_NAMES = ["Disciplined Builder", "Getting-By Saver", "Stretched Spender",
                  "Over-Leveraged / At-Risk", "Wealth Accumulator"]

_SEGMENT_ADVICE = {
    "Disciplined Builder":      "You're on track. Focus on optimising returns and tax efficiency.",
    "Getting-By Saver":         "Solid habits, thin buffer. Prioritise emergency fund, then step up SIPs.",
    "Stretched Spender":        "Lifestyle is outrunning income. Reclaim discretionary spend and automate savings.",
    "Over-Leveraged / At-Risk": "Debt is the emergency. Attack high-interest balances before any investing.",
    "Wealth Accumulator":       "Strong surplus. Diversify, plan for long-term goals and tax.",
}


def segment_customer(metrics: dict) -> dict:
    """
    Assign the user to the nearest behavioural cohort via KMeans on the
    reference library. Mirrors BQML CREATE MODEL ... model_type='kmeans'.
    """
    lib = _PERSONA_LIBRARY.copy()
    scaler = StandardScaler().fit(lib)
    lib_scaled = scaler.transform(lib)

    km = KMeans(n_clusters=len(lib), n_init=10, random_state=42).fit(lib_scaled)
    # map each cluster to the persona whose row is closest to that centroid
    cluster_to_name = {}
    for ci, centroid in enumerate(km.cluster_centers_):
        dists = np.linalg.norm(lib_scaled - centroid, axis=1)
        cluster_to_name[ci] = _SEGMENT_NAMES[int(dists.argmin())]

    cc_norm = min(1.0, metrics["cc_annual_interest"] / 20000)
    user_vec = pd.DataFrame([[metrics["savings_rate"], metrics["disc_ratio"],
                          metrics["dti"], metrics["emergency_months"], cc_norm]], columns=lib.columns)
    user_scaled = scaler.transform(user_vec)
    cluster = int(km.predict(user_scaled)[0])
    name = cluster_to_name[cluster]

    return {"segment": name, "advice": _SEGMENT_ADVICE[name]}


if __name__ == "__main__":
    from analytics_engine import compute_metrics
    df = pd.read_csv("data/transactions.csv", parse_dates=["txn_date"])
    m = compute_metrics(df)

    f = forecast_next_month_spend(df)
    print("=== SPEND FORECAST (discretionary) ===")
    print(f"  next month: Rs.{f['forecast']:,}  ({f['direction']}, trend {f['trend']:+})")
    print(f"  last actual Rs.{f['last_actual']:,} | avg Rs.{f['avg']:,}")

    seg = segment_customer(m)
    print(f"\n=== SEGMENT ===\n  {seg['segment']}\n  -> {seg['advice']}")
