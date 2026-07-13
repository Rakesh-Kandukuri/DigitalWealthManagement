"""
analytics_engine.py
-------------------
THE ANALYTICAL BRAIN. Turns raw transactions into *behaviour* and a set of
domain-grade financial health metrics. This is deliberately pure-Python/pandas
so it (a) runs anywhere for the demo and (b) mirrors 1:1 the BigQuery SQL in
sql/bigquery_ml.sql (the production/scale path).

Design philosophy encoded here = "control the controllables":
  CONTROLLABLE  -> savings rate, discretionary spend, leakage, high-interest debt
  UNCONTROLLABLE-> market returns, inflation, income shocks (we educate, not promise)

All ratios follow standard personal-finance benchmarks:
  - 50/30/20 rule (needs/wants/savings)
  - Emergency fund: 3-6 months of essential expenses
  - DTI (debt-to-income) < 40% safe, banks flag > 50%
  - Fixed-expense ratio < 50%
"""

from __future__ import annotations
import numpy as np
import pandas as pd

from data_generator import PERSONA

# Benchmarks (a bank's wealth desk would keep these in a config table)
TARGET_SAVINGS_RATE = 0.20
EMERGENCY_MONTHS_TARGET = 6
DTI_SAFE = 0.40
FIXED_RATIO_SAFE = 0.50
DISCRETIONARY_TARGET = 0.30


def monthly_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate transactions into a per-month, per-super_category view."""
    d = df.copy()
    d["month"] = d["txn_date"].dt.to_period("M").dt.to_timestamp()
    piv = (d.pivot_table(index="month", columns="super_category",
                         values="amount", aggfunc="sum", fill_value=0.0)
             .reset_index())
    for col in ["INCOME", "FIXED", "ESSENTIAL", "DISCRETIONARY", "FINANCIAL"]:
        if col not in piv:
            piv[col] = 0.0
    # spend columns are negative -> convert to positive magnitudes
    piv["income"]        = piv["INCOME"]
    piv["fixed"]         = -piv["FIXED"]
    piv["essential"]     = -piv["ESSENTIAL"]
    piv["discretionary"] = -piv["DISCRETIONARY"]
    # FINANCIAL splits into "debt servicing" vs "investing"
    fin = d[d.super_category == "FINANCIAL"].copy()
    inv = (-fin[fin.category.str.contains("Investment")]
           .groupby(fin[fin.category.str.contains("Investment")]["month"])["amount"].sum())
    piv["investment"] = piv["month"].map(inv).fillna(0.0)
    piv["debt_payment"] = -piv["FINANCIAL"] - piv["investment"]
    # CONSUMPTION excludes investment (SIP/PPF are savings, not spending)
    piv["total_spend"] = piv["fixed"] + piv["essential"] + piv["discretionary"] + piv["debt_payment"]
    # net_cashflow = amount SAVED this month (liquid surplus + what got invested)
    piv["net_cashflow"] = piv["income"] - piv["total_spend"]
    piv["savings_rate"] = (piv["net_cashflow"] / piv["income"]).replace([np.inf, -np.inf], 0)
    # liquid change = surplus after money that left to investments
    piv["liquid_flow"] = piv["net_cashflow"] - piv["investment"]
    return piv[["month", "income", "fixed", "essential", "discretionary",
                "investment", "debt_payment", "total_spend",
                "net_cashflow", "savings_rate", "liquid_flow"]]


def category_breakdown(df: pd.DataFrame, months: int = 1) -> pd.DataFrame:
    """Top spend categories over the last `months` months (for the UI donut)."""
    cutoff = df["txn_date"].max() - pd.DateOffset(months=months) + pd.Timedelta(days=1)
    d = df[(df["txn_date"] >= cutoff) & (df["amount"] < 0)].copy()
    out = (d.groupby(["super_category", "category"])["amount"]
             .sum().abs().reset_index()
             .sort_values("amount", ascending=False))
    out.rename(columns={"amount": "spend"}, inplace=True)
    return out


def detect_subscriptions(df: pd.DataFrame) -> pd.DataFrame:
    """Silent-leakage detector: recurring same-amount debits = subscriptions."""
    subs = df[df.category == "Subscription"].copy()
    g = (subs.groupby("merchant")
              .agg(monthly_cost=("amount", lambda x: -x.mean()),
                   months_seen=("amount", "count"))
              .reset_index()
              .sort_values("monthly_cost", ascending=False))
    g["annual_cost"] = (g["monthly_cost"] * 12).round(0)
    return g


def credit_card_cost(df: pd.DataFrame, persona: dict = None) -> dict:
    """
    Estimate revolving-debt interest bleed. Rahul pays only part of his bill,
    so a balance revolves at the card APR -- the single biggest wealth leak.
    """
    apr = (persona or PERSONA)["credit_card_apr"]
    mf = monthly_frame(df)
    # crude but demo-honest: assume avg unpaid balance ~ 1.5x avg monthly payment
    avg_payment = mf["debt_payment"].mean()
    est_revolving_balance = avg_payment * 1.5
    monthly_interest = est_revolving_balance * apr / 12
    return {
        "apr": apr,
        "est_revolving_balance": round(est_revolving_balance),
        "monthly_interest": round(monthly_interest),
        "annual_interest": round(monthly_interest * 12),
    }


def compute_metrics(df: pd.DataFrame, persona: dict = None) -> dict:
    """The headline metrics + a 0-100 Financial Health Score."""
    mf = monthly_frame(df)
    recent = mf.tail(3)  # last 3 months = current behaviour

    income = recent["income"].mean()
    fixed = recent["fixed"].mean()
    essential = recent["essential"].mean()
    discretionary = recent["discretionary"].mean()
    debt_payment = recent["debt_payment"].mean()
    investment = recent["investment"].mean()
    savings_rate = recent["savings_rate"].mean()

    emis = df[df.category.str.contains("EMI")].copy()
    monthly_emi = emis.groupby(emis.txn_date.dt.to_period("M"))["amount"].sum().abs().mean()
    dti = monthly_emi / income if income else 0

    liquid = (persona or PERSONA)["liquid_savings_start"] + mf["liquid_flow"].sum()
    monthly_essential_burn = fixed + essential
    emergency_months = liquid / monthly_essential_burn if monthly_essential_burn else 0

    cc = credit_card_cost(df, persona)
    fixed_ratio = fixed / income if income else 0
    disc_ratio = discretionary / income if income else 0

    # ---- Financial Health Score (0-100), weighted like a wealth desk would ----
    def clip(x): return float(max(0, min(1, x)))
    s_savings   = clip(savings_rate / TARGET_SAVINGS_RATE)          # 25%
    s_emergency = clip(emergency_months / EMERGENCY_MONTHS_TARGET)  # 25%
    s_dti       = clip(1 - dti / DTI_SAFE) if dti < DTI_SAFE else 0 # 20%
    s_disc      = clip(1 - (disc_ratio - DISCRETIONARY_TARGET) / DISCRETIONARY_TARGET) \
                    if disc_ratio > DISCRETIONARY_TARGET else 1.0   # 15%
    s_cc        = 0.0 if cc["annual_interest"] > 20000 else \
                  clip(1 - cc["annual_interest"] / 20000)           # 15%
    score = round(100 * (0.25*s_savings + 0.25*s_emergency +
                         0.20*s_dti + 0.15*s_disc + 0.15*s_cc))

    band = ("Critical" if score < 35 else "Needs Work" if score < 55
            else "Fair" if score < 70 else "Good" if score < 85 else "Excellent")

    return {
        "income": round(income), "fixed": round(fixed), "essential": round(essential),
        "discretionary": round(discretionary), "debt_payment": round(debt_payment),
        "investment": round(investment), "savings_rate": round(savings_rate, 3),
        "monthly_emi": round(monthly_emi), "dti": round(dti, 3),
        "liquid_savings": round(liquid), "emergency_months": round(emergency_months, 1),
        "fixed_ratio": round(fixed_ratio, 3), "disc_ratio": round(disc_ratio, 3),
        "cc_annual_interest": cc["annual_interest"], "cc_apr": cc["apr"],
        "cc_revolving_balance": cc["est_revolving_balance"],
        "health_score": score, "health_band": band,
        "targets": {
            "savings_rate": TARGET_SAVINGS_RATE, "emergency_months": EMERGENCY_MONTHS_TARGET,
            "dti_safe": DTI_SAFE, "discretionary": DISCRETIONARY_TARGET,
        },
    }


def generate_nudges(m: dict, df: pd.DataFrame) -> list[dict]:
    """
    Behavioural nudges, ranked by financial impact. Each is an ACTIONABLE lever
    on a controllable -- this is the product's actual value.
    """
    nudges = []

    if m["cc_annual_interest"] > 5000:
        nudges.append({
            "priority": 1, "type": "DEBT",
            "title": "Kill your credit-card interest first (debt avalanche)",
            "detail": (f"You're bleeding ~Rs.{m['cc_annual_interest']:,}/yr in interest at "
                       f"{int(m['cc_apr']*100)}% APR on a revolving balance of ~Rs.{m['cc_revolving_balance']:,}. "
                       "No investment reliably beats a 42% guaranteed loss. Clear this before investing."),
            "impact": m["cc_annual_interest"],
        })

    if m["emergency_months"] < 3:
        gap = round((3 * (m["fixed"] + m["essential"])) - m["liquid_savings"])
        nudges.append({
            "priority": 2, "type": "SAFETY",
            "title": "Build a 3-month emergency fund",
            "detail": (f"You have only {m['emergency_months']} months of expenses saved. "
                       f"A job loss today = trouble. Target a Rs.{gap:,} buffer in a liquid "
                       "fund / sweep-in FD before anything else."),
            "impact": gap,
        })

    subs = detect_subscriptions(df)
    if not subs.empty:
        annual = int(subs["annual_cost"].sum())
        top = ", ".join(subs["merchant"].head(3))
        nudges.append({
            "priority": 3, "type": "LEAKAGE",
            "title": "Plug subscription leakage",
            "detail": (f"Rs.{annual:,}/yr goes to subscriptions ({top}...). "
                       "Audit these -- cancelling half funds a real SIP."),
            "impact": annual // 2,
        })

    if m["disc_ratio"] > m["targets"]["discretionary"]:
        over = round((m["disc_ratio"] - m["targets"]["discretionary"]) * m["income"])
        nudges.append({
            "priority": 4, "type": "SPENDING",
            "title": "Rein in 'wants' spending (50/30/20)",
            "detail": (f"Discretionary is {int(m['disc_ratio']*100)}% of income vs a 30% target "
                       f"-- ~Rs.{over:,}/mo over. Food delivery + shopping are the culprits. "
                       "Redirect this to your goals."),
            "impact": over * 12,
        })

    if m["savings_rate"] < m["targets"]["savings_rate"]:
        nudges.append({
            "priority": 5, "type": "SAVINGS",
            "title": "Automate 'pay yourself first'",
            "detail": (f"You save {int(m['savings_rate']*100)}% vs a 20% target. Automate a SIP "
                       "on salary day so saving happens before spending, not after."),
            "impact": round((m["targets"]["savings_rate"] - m["savings_rate"]) * m["income"] * 12),
        })

    return sorted(nudges, key=lambda x: -x["impact"])


def goal_plan(monthly_income: float, target_amount: float, months: int,
              expected_return: float = 0.11) -> dict:
    """Back-calculate the monthly SIP needed to hit a goal (future value of annuity)."""
    r = expected_return / 12
    if r == 0:
        sip = target_amount / months
    else:
        sip = target_amount * r / (((1 + r) ** months) - 1)
    return {
        "target_amount": round(target_amount), "months": months,
        "monthly_sip": round(sip), "expected_return": expected_return,
        "pct_of_income": round(sip / monthly_income, 3) if monthly_income else 0,
    }


if __name__ == "__main__":
    df = pd.read_csv("data/transactions.csv", parse_dates=["txn_date"])
    m = compute_metrics(df)
    print("=== FINANCIAL HEALTH ===")
    for k, v in m.items():
        if k not in ("targets",):
            print(f"  {k:22s}: {v}")
    print(f"\n  SCORE: {m['health_score']}/100  ({m['health_band']})")
    print("\n=== TOP NUDGES ===")
    for n in generate_nudges(m, df):
        print(f"  [{n['type']}] {n['title']}  (~Rs.{n['impact']:,} impact)")
    print("\n=== GOAL: Rs.3L emergency fund in 18 months ===")
    print("  ", goal_plan(m["income"], 300000, 18))
