"""
personas.py
-----------
Three realistic IDBI-style customers so anyone logging in can see a profile they
relate to. Each has its OWN transaction history that produces its target zone:

  🔴 RED    — over-leveraged, drowning in EMIs + revolving card debt, ~0 savings
  🟠 ORANGE — stretched, thin savings, creeping card use (the classic middle class)
  🟢 GREEN  — disciplined, healthy savings, pays card in full, real emergency fund

The generator is parameterised by a persona config, so the same realistic engine
produces three very different, believable people.
"""
from __future__ import annotations
import os
import numpy as np
import pandas as pd
from datetime import date, timedelta

# merchant -> (category, super_category)
CATALOG = {
    "Salary Credit": ("Salary", "INCOME"),
    "Freelance Payout": ("Side Income", "INCOME"),
    "House Rent": ("Rent", "FIXED"),
    "Home Loan EMI": ("Home Loan EMI", "FIXED"),
    "Car Loan EMI": ("Car Loan EMI", "FIXED"),
    "Personal Loan EMI": ("Personal Loan EMI", "FIXED"),
    "LIC Premium": ("Insurance", "FIXED"),
    "School Fees": ("School Fees", "FIXED"),
    "BigBasket": ("Groceries", "ESSENTIAL"),
    "DMart": ("Groceries", "ESSENTIAL"),
    "Electricity Bill": ("Utilities", "ESSENTIAL"),
    "Broadband": ("Utilities", "ESSENTIAL"),
    "Mobile Postpaid": ("Telecom", "ESSENTIAL"),
    "Petrol": ("Fuel", "ESSENTIAL"),
    "Pharmacy": ("Healthcare", "ESSENTIAL"),
    "Swiggy": ("Food Delivery", "DISCRETIONARY"),
    "Zomato": ("Food Delivery", "DISCRETIONARY"),
    "Amazon": ("Shopping", "DISCRETIONARY"),
    "Flipkart": ("Shopping", "DISCRETIONARY"),
    "Movies": ("Entertainment", "DISCRETIONARY"),
    "Cafe": ("Dining Out", "DISCRETIONARY"),
    "Cab": ("Cab/Travel", "DISCRETIONARY"),
    "Netflix": ("Subscription", "DISCRETIONARY"),
    "Prime": ("Subscription", "DISCRETIONARY"),
    "Spotify": ("Subscription", "DISCRETIONARY"),
    "Gym": ("Subscription", "DISCRETIONARY"),
    "Credit Card Bill": ("Credit Card Payment", "FINANCIAL"),
    "Mutual Fund SIP": ("Investment (SIP)", "FINANCIAL"),
    "PPF": ("Investment (PPF)", "FINANCIAL"),
}

# ------------------------------------------------------------------ personas
PERSONAS = {
    "GREEN": {
        "customer_id": "IDBI0002", "name": "Priya Nair", "age": 34, "city": "Kochi",
        "zone_hint": "Green", "monthly_salary": 95000, "liquid_savings_start": 70000,
        "credit_card_apr": 0.42,
        "rent": 19000, "home_emi": 0, "car_emi": 9000, "personal_emi": 5000,
        "lic": 2500, "school": 0,
        "grocery_n": (5, 8), "grocery_amt": (500, 2200),
        "food_n": (7, 10), "food_amt": (280, 700),
        "shop_n": (3, 6), "shop_amt": (1500, 5000),
        "fun_n": (3, 5), "fun_amt": (300, 1200),
        "trip_prob": 0.2, "creep": 0.01,
        "card_pays_full": True, "card_bill": (4000, 8000),
        "sip": 4000, "ppf_prob": 0.3,
    },
    "ORANGE": {
        "customer_id": "IDBI0001", "name": "Rahul Sharma", "age": 32, "city": "Hyderabad",
        "zone_hint": "Orange", "monthly_salary": 88000, "liquid_savings_start": 118000,
        "credit_card_apr": 0.42,
        "rent": 18000, "home_emi": 12000, "car_emi": 0, "personal_emi": 6000,
        "lic": 2800, "school": 12000,
        "grocery_n": (5, 8), "grocery_amt": (600, 2600),
        "food_n": (10, 15), "food_amt": (280, 800),
        "shop_n": (3, 6), "shop_amt": (1200, 5200),
        "fun_n": (2, 5), "fun_amt": (300, 1500),
        "trip_prob": 0.3, "creep": 0.04,
        "card_pays_full": False, "card_bill": (28000, 44000), "card_pay_frac": (0.18, 0.32),
        "sip": 3000, "ppf_prob": 0.2,
    },
    "RED": {
        "customer_id": "IDBI0003", "name": "Imran Khan", "age": 38, "city": "Mumbai",
        "zone_hint": "Red", "monthly_salary": 120000, "liquid_savings_start": 235000,
        "credit_card_apr": 0.42,
        "rent": 0, "home_emi": 40000, "car_emi": 15000, "personal_emi": 12000,
        "lic": 0, "school": 18000,
        "grocery_n": (6, 9), "grocery_amt": (800, 3200),
        "food_n": (10, 16), "food_amt": (300, 900),
        "shop_n": (4, 7), "shop_amt": (1000, 6000),
        "fun_n": (3, 6), "fun_amt": (400, 1800),
        "trip_prob": 0.35, "creep": 0.06,
        "card_pays_full": False, "card_bill": (35000, 55000), "card_pay_frac": (0.15, 0.30),
        "sip": 0, "ppf_prob": 0.0,
    },
}


def _month_starts(n):
    today = date.today().replace(day=1)
    out = []
    for i in range(n, 0, -1):
        y, mo = today.year, today.month - i
        while mo <= 0:
            mo += 12; y -= 1
        out.append(date(y, mo, 1))
    return out


def generate_for(key: str, n_months: int = 6, seed: int = 42) -> pd.DataFrame:
    cfg = PERSONAS[key]
    _seed_map = {"GREEN": 101, "ORANGE": 202, "RED": 303}
    rng = np.random.default_rng(seed + _seed_map.get(key, 0))
    rows = []

    def tx(d, merchant, amt, ttype):
        cat, sup = CATALOG[merchant]
        rows.append({"txn_date": d, "merchant": merchant, "category": cat,
                     "super_category": sup, "amount": round(float(amt), 2), "txn_type": ttype})

    for mi, ms in enumerate(_month_starts(n_months)):
        creep = 1.0 + cfg["creep"] * mi
        tx(ms, "Salary Credit", cfg["monthly_salary"], "CREDIT")
        if rng.random() < 0.3:
            tx(ms + timedelta(days=int(rng.integers(5, 25))), "Freelance Payout",
               rng.integers(4000, 12000), "CREDIT")
        # fixed
        if cfg["rent"]:        tx(ms + timedelta(days=2), "House Rent", -cfg["rent"], "DEBIT")
        if cfg["home_emi"]:    tx(ms + timedelta(days=4), "Home Loan EMI", -cfg["home_emi"], "DEBIT")
        if cfg["car_emi"]:     tx(ms + timedelta(days=5), "Car Loan EMI", -cfg["car_emi"], "DEBIT")
        if cfg["personal_emi"]:tx(ms + timedelta(days=6), "Personal Loan EMI", -cfg["personal_emi"], "DEBIT")
        if cfg["lic"]:         tx(ms + timedelta(days=7), "LIC Premium", -cfg["lic"], "DEBIT")
        if cfg["school"] and ms.month in (4, 7, 10, 1):
            tx(ms + timedelta(days=8), "School Fees", -cfg["school"], "DEBIT")
        # essentials
        for _ in range(int(rng.integers(*cfg["grocery_n"]))):
            tx(ms + timedelta(days=int(rng.integers(1, 28))), rng.choice(["BigBasket", "DMart"]),
               -rng.integers(*cfg["grocery_amt"]), "DEBIT")
        tx(ms + timedelta(days=9), "Electricity Bill", -rng.integers(1800, 3600), "DEBIT")
        tx(ms + timedelta(days=12), "Broadband", -1199, "DEBIT")
        tx(ms + timedelta(days=15), "Mobile Postpaid", -799, "DEBIT")
        for _ in range(int(rng.integers(2, 4))):
            tx(ms + timedelta(days=int(rng.integers(1, 28))), "Petrol", -rng.integers(1500, 3500), "DEBIT")
        if rng.random() < 0.6:
            tx(ms + timedelta(days=int(rng.integers(1, 28))), "Pharmacy", -rng.integers(400, 2000), "DEBIT")
        # discretionary
        for _ in range(int(rng.integers(*cfg["food_n"]))):
            tx(ms + timedelta(days=int(rng.integers(1, 28))), rng.choice(["Swiggy", "Zomato"]),
               -rng.integers(*cfg["food_amt"]) * creep, "DEBIT")
        for _ in range(int(rng.integers(*cfg["shop_n"]))):
            tx(ms + timedelta(days=int(rng.integers(1, 28))), rng.choice(["Amazon", "Flipkart"]),
               -rng.integers(*cfg["shop_amt"]) * creep, "DEBIT")
        for _ in range(int(rng.integers(*cfg["fun_n"]))):
            tx(ms + timedelta(days=int(rng.integers(1, 28))), rng.choice(["Movies", "Cafe", "Cab"]),
               -rng.integers(*cfg["fun_amt"]) * creep, "DEBIT")
        if rng.random() < cfg["trip_prob"]:
            tx(ms + timedelta(days=int(rng.integers(1, 28))), "Cab", -rng.integers(6000, 18000), "DEBIT")
        for m_, amt in [("Netflix", -649), ("Prime", -299), ("Spotify", -119), ("Gym", -1200)]:
            tx(ms + timedelta(days=int(rng.integers(1, 28))), m_, amt, "DEBIT")
        # financial
        bill = rng.integers(*cfg["card_bill"])
        if cfg["card_pays_full"]:
            tx(ms + timedelta(days=20), "Credit Card Bill", -bill, "DEBIT")
        else:
            frac = rng.uniform(*cfg["card_pay_frac"])
            tx(ms + timedelta(days=20), "Credit Card Bill", -int(bill * frac), "DEBIT")
        if cfg["sip"]:
            tx(ms + timedelta(days=5), "Mutual Fund SIP", -cfg["sip"], "DEBIT")
        if rng.random() < cfg["ppf_prob"]:
            tx(ms + timedelta(days=25), "PPF", -rng.integers(2000, 5000), "DEBIT")

    df = pd.DataFrame(rows).sort_values("txn_date").reset_index(drop=True)
    df["txn_date"] = pd.to_datetime(df["txn_date"])
    df.insert(0, "customer_id", cfg["customer_id"])
    df.insert(1, "txn_id", ["TXN%06d" % i for i in range(1, len(df) + 1)])
    return df


if __name__ == "__main__":
    outdir = os.path.join(os.path.dirname(__file__), "..", "data")
    os.makedirs(outdir, exist_ok=True)
    for key in PERSONAS:
        df = generate_for(key)
        df.to_csv(os.path.join(outdir, f"tx_{key.lower()}.csv"), index=False)
        print(f"{PERSONAS[key]['zone_hint']:7s} {PERSONAS[key]['name']:14s} -> {len(df)} txns")
