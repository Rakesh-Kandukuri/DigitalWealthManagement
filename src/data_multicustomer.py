"""
data_multicustomer.py
---------------------
Produces a small SHARED dataset (customers_monthly.csv) in the agreed schema so
the whole hackathon team demos on identical data, and BigQuery ML has rows to
train the zone classifier. One representative customer per zone.

Schema matches the BigQuery ML training table exactly:
customer_id, name, month, income, emi, groceries, bills, medical, travel,
shopping, credit_card_spend, savings, emergency_fund, investments, risk_zone
"""
from __future__ import annotations
import os
import numpy as np
import pandas as pd

RNG = np.random.default_rng(7)

# name, income, emi, base_groceries, base_bills, card, savings, ef, invest, drift, zone
PROFILES = [
    ("C001", "Rahul Sharma",  88000, 44000, 22000, 9000, 20000,  2000,  90000, 3000, "worsen", "Orange"),
    ("C002", "Priya Nair",    75000, 15000, 16000, 7000,  4000, 12000, 180000, 6000, "steady", "Green"),
    ("C003", "Imran Khan",   120000, 66000, 30000,11000, 34000,  1000,   5000,    0, "worsen", "Red"),
    ("C004", "Sunita Reddy",  95000, 28000, 20000, 8000,  9000,  9000, 120000, 4000, "improve","Yellow"),
    ("C005", "Arjun Mehta",  160000, 30000, 26000,10000,  3000, 40000, 600000,25000, "steady", "Blue"),
]

MONTHS = pd.period_range("2025-08", periods=6, freq="M").astype(str)


def _month_row(cid, name, income, emi, groc, bills, card, sav, ef, inv, mi, drift, zone):
    # apply a 6-month behavioural drift
    if drift == "worsen":
        card = card * (1 + 0.06 * mi); sav = max(0, sav * (1 - 0.15 * mi)); ef = max(0, ef * (1 - 0.03 * mi))
    elif drift == "improve":
        card = card * (1 - 0.06 * mi); sav = sav * (1 + 0.12 * mi); ef = ef * (1 + 0.06 * mi)
    medical = int(RNG.choice([0, 0, 1500, 5000]))
    travel = int(RNG.choice([0, 0, 0, 8000]))
    shopping = int(max(0, RNG.normal(card * 0.4, 1500)))
    return {
        "customer_id": cid, "name": name, "month": MONTHS[mi],
        "income": int(income), "emi": int(emi),
        "groceries": int(max(0, RNG.normal(groc, 1500))),
        "bills": int(max(0, RNG.normal(bills, 800))),
        "medical": medical, "travel": travel, "shopping": shopping,
        "credit_card_spend": int(card), "savings": int(sav),
        "emergency_fund": int(ef), "investments": int(inv),
        "risk_zone": zone,
    }


def generate() -> pd.DataFrame:
    rows = []
    for p in PROFILES:
        cid, name, income, emi, groc, bills, card, sav, ef, inv, drift, zone = p
        for mi in range(len(MONTHS)):
            rows.append(_month_row(cid, name, income, emi, groc, bills, card, sav, ef, inv, mi, drift, zone))
    return pd.DataFrame(rows)


if __name__ == "__main__":
    df = generate()
    out = os.path.join(os.path.dirname(__file__), "..", "data", "customers_monthly.csv")
    df.to_csv(out, index=False)
    print(df.groupby(["customer_id", "name", "risk_zone"]).size().reset_index(name="months").to_string(index=False))
    print(f"\nSaved {len(df)} rows -> data/customers_monthly.csv")
