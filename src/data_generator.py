"""
data_generator.py
-----------------
Generates a realistic ~6-month transaction history for a middle-class salaried
Indian user (the demo persona). Deterministic (seeded) so your live demo is
always the same story: salary in, EMIs, credit-card revolving debt, grocery,
UPI impulse spends, subscriptions, and a thin savings trickle.

Why synthetic: you will not get real customer bank data in a hackathon, and a
persona you control produces a much cleaner, more convincing demo narrative.
Swap this out for a BigQuery table read in production -- schema is identical.
"""

from __future__ import annotations
import numpy as np
import pandas as pd
from datetime import date, timedelta

RNG = np.random.default_rng(42)

# ----- Persona: "Rahul Sharma", 32, private-sector employee, Hyderabad --------
PERSONA = {
    "customer_id": "CUST00001",
    "name": "Rahul Sharma",
    "age": 32,
    "city": "Hyderabad",
    "monthly_salary": 85000,          # net credit
    "liquid_savings_start": 150000,    # savings/current balance at t0 (thin!)
    "credit_card_limit": 200000,
    "credit_card_apr": 0.42,          # 42% p.a. -- the wealth killer
}

# Merchant catalogue -> (category, super_category)
# super_category buckets: FIXED, ESSENTIAL, DISCRETIONARY, FINANCIAL, INCOME
CATALOG = {
    # INCOME
    "ACME Corp Salary":        ("Salary", "INCOME"),
    "Freelance Payout":        ("Side Income", "INCOME"),
    # FIXED obligations
    "Prestige Apartments Rent":("Rent", "FIXED"),
    "HDFC Home Loan EMI":      ("Home Loan EMI", "FIXED"),
    "Bajaj Personal Loan EMI": ("Personal Loan EMI", "FIXED"),
    "LIC Premium":             ("Insurance", "FIXED"),
    "Bright Future School":    ("School Fees", "FIXED"),
    # ESSENTIAL
    "BigBasket":               ("Groceries", "ESSENTIAL"),
    "DMart":                   ("Groceries", "ESSENTIAL"),
    "Reliance Fresh":          ("Groceries", "ESSENTIAL"),
    "TSSPDCL Electricity":     ("Utilities", "ESSENTIAL"),
    "Airtel Broadband":        ("Utilities", "ESSENTIAL"),
    "Jio Postpaid":            ("Telecom", "ESSENTIAL"),
    "Indian Oil Petrol":       ("Fuel", "ESSENTIAL"),
    "Apollo Pharmacy":         ("Healthcare", "ESSENTIAL"),
    # DISCRETIONARY ("wants" -- the controllables)
    "Swiggy":                  ("Food Delivery", "DISCRETIONARY"),
    "Zomato":                  ("Food Delivery", "DISCRETIONARY"),
    "Amazon":                  ("Shopping", "DISCRETIONARY"),
    "Flipkart":                ("Shopping", "DISCRETIONARY"),
    "Myntra":                  ("Shopping", "DISCRETIONARY"),
    "PVR Cinemas":             ("Entertainment", "DISCRETIONARY"),
    "Starbucks":               ("Dining Out", "DISCRETIONARY"),
    "Uber":                    ("Cab/Travel", "DISCRETIONARY"),
    "MakeMyTrip":              ("Travel", "DISCRETIONARY"),
    # Subscriptions (silent leakage)
    "Netflix":                 ("Subscription", "DISCRETIONARY"),
    "Amazon Prime":            ("Subscription", "DISCRETIONARY"),
    "Spotify":                 ("Subscription", "DISCRETIONARY"),
    "Cult.fit Gym":            ("Subscription", "DISCRETIONARY"),
    "Hotstar":                 ("Subscription", "DISCRETIONARY"),
    # FINANCIAL
    "SBI Credit Card Bill":    ("Credit Card Payment", "FINANCIAL"),
    "Axis Mutual Fund SIP":    ("Investment (SIP)", "FINANCIAL"),
    "PPF Contribution":        ("Investment (PPF)", "FINANCIAL"),
}


def _month_starts(n_months: int) -> list[date]:
    today = date.today().replace(day=1)
    starts = []
    for i in range(n_months, 0, -1):
        y = today.year
        m = today.month - i
        while m <= 0:
            m += 12
            y -= 1
        starts.append(date(y, m, 1))
    return starts


def _txn(rows, d, merchant, amount, ttype):
    cat, sup = CATALOG[merchant]
    rows.append({
        "txn_date": d,
        "merchant": merchant,
        "category": cat,
        "super_category": sup,
        "amount": round(float(amount), 2),   # +credit / -debit
        "txn_type": ttype,                    # CREDIT / DEBIT
    })


def generate(n_months: int = 6) -> pd.DataFrame:
    rows: list[dict] = []
    for mi, mstart in enumerate(_month_starts(n_months)):
        # lifestyle inflation: discretionary creeps up ~3%/month
        creep = 1.0 + 0.03 * mi

        # --- INCOME: salary on the 1st ---
        _txn(rows, mstart, "ACME Corp Salary", PERSONA["monthly_salary"], "CREDIT")
        if RNG.random() < 0.35:  # occasional freelance
            _txn(rows, mstart + timedelta(days=int(RNG.integers(5, 25))),
                 "Freelance Payout", RNG.integers(4000, 12000), "CREDIT")

        # --- FIXED (same dates each month) ---
        _txn(rows, mstart + timedelta(days=2),  "Prestige Apartments Rent", -18000, "DEBIT")
        _txn(rows, mstart + timedelta(days=4),  "HDFC Home Loan EMI",       -12000, "DEBIT")
        _txn(rows, mstart + timedelta(days=6),  "Bajaj Personal Loan EMI",   -5000, "DEBIT")
        _txn(rows, mstart + timedelta(days=7),  "LIC Premium",               -2800, "DEBIT")
        if mstart.month in (4, 7, 10, 1):  # quarterly fee
            _txn(rows, mstart + timedelta(days=8), "Bright Future School", -12000, "DEBIT")

        # --- ESSENTIAL ---
        for _ in range(int(RNG.integers(5, 8))):  # groceries
            m = RNG.choice(["BigBasket", "DMart", "Reliance Fresh"])
            _txn(rows, mstart + timedelta(days=int(RNG.integers(1, 28))),
                 m, -RNG.integers(500, 2500), "DEBIT")
        _txn(rows, mstart + timedelta(days=9),  "TSSPDCL Electricity", -RNG.integers(1800, 3600), "DEBIT")
        _txn(rows, mstart + timedelta(days=12), "Airtel Broadband",    -1499, "DEBIT")
        _txn(rows, mstart + timedelta(days=15), "Jio Postpaid",        -799,  "DEBIT")
        for _ in range(int(RNG.integers(2, 4))):  # fuel
            _txn(rows, mstart + timedelta(days=int(RNG.integers(1, 28))),
                 "Indian Oil Petrol", -RNG.integers(1500, 3500), "DEBIT")
        if RNG.random() < 0.6:
            _txn(rows, mstart + timedelta(days=int(RNG.integers(1, 28))),
                 "Apollo Pharmacy", -RNG.integers(400, 2000), "DEBIT")

        # --- DISCRETIONARY (the controllables) ---
        for _ in range(int(RNG.integers(6, 11))):  # food delivery = impulse
            m = RNG.choice(["Swiggy", "Zomato"])
            _txn(rows, mstart + timedelta(days=int(RNG.integers(1, 28))),
                 m, -RNG.integers(200, 650) * creep, "DEBIT")
        for _ in range(int(RNG.integers(2, 5))):   # shopping
            m = RNG.choice(["Amazon", "Flipkart", "Myntra"])
            _txn(rows, mstart + timedelta(days=int(RNG.integers(1, 28))),
                 m, -RNG.integers(600, 3500) * creep, "DEBIT")
        for _ in range(int(RNG.integers(2, 5))):   # dining / cabs / movies
            m = RNG.choice(["Starbucks", "PVR Cinemas", "Uber"])
            _txn(rows, mstart + timedelta(days=int(RNG.integers(1, 28))),
                 m, -RNG.integers(300, 1500) * creep, "DEBIT")
        if RNG.random() < 0.25:  # occasional trip
            _txn(rows, mstart + timedelta(days=int(RNG.integers(1, 28))),
                 "MakeMyTrip", -RNG.integers(6000, 20000), "DEBIT")

        # --- SUBSCRIPTIONS (silent leakage; some forgotten) ---
        for m, amt in [("Netflix", -649), ("Amazon Prime", -299),
                       ("Spotify", -119), ("Cult.fit Gym", -1500), ("Hotstar", -299)]:
            _txn(rows, mstart + timedelta(days=int(RNG.integers(1, 28))), m, amt, "DEBIT")

        # --- FINANCIAL: credit card revolving + thin investing ---
        # Rahul only pays PART of his card bill -> revolving debt builds (bad!)
        card_bill = RNG.integers(12000, 22000)
        card_payment = -int(card_bill * RNG.uniform(0.25, 0.55))  # partial payment
        _txn(rows, mstart + timedelta(days=20), "SBI Credit Card Bill", card_payment, "DEBIT")
        _txn(rows, mstart + timedelta(days=5),  "Axis Mutual Fund SIP", -3000, "DEBIT")
        if RNG.random() < 0.5:
            _txn(rows, mstart + timedelta(days=25), "PPF Contribution", -2000, "DEBIT")

    df = pd.DataFrame(rows).sort_values("txn_date").reset_index(drop=True)
    df["txn_date"] = pd.to_datetime(df["txn_date"])
    df.insert(0, "customer_id", PERSONA["customer_id"])
    df.insert(1, "txn_id", ["TXN%06d" % i for i in range(1, len(df) + 1)])
    return df


if __name__ == "__main__":
    df = generate()
    print(df.head(15).to_string())
    print(f"\nRows: {len(df)}  |  Date range: {df.txn_date.min().date()} -> {df.txn_date.max().date()}")
    df.to_csv("data/transactions.csv", index=False)
    print("Saved -> data/transactions.csv")
