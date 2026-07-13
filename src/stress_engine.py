"""
stress_engine.py
----------------
THE STRESS-RELIEVER CORE (the product vision).

This layer reframes the numbers the way a middle-class user actually feels them:
a single Financial STRESS Score (0-100, HIGH = BAD) and a traffic-light ZONE.
It then produces recovery plans, an extra-income allocator, a future-expense
planner, and a timeline simulator ("with discipline you reach Green in N months").

Scoring weights follow the agreed model:
  EMI burden 25 | Credit-card dependency 20 | Cashflow gap 20 |
  Emergency-fund weakness 15 | Future-expense readiness 10 |
  Savings discipline 5 | Insurance/protection gap 5

Zones (stress score):
  0-30 Blue (wealth growth) | 31-45 Green (stable) | 46-60 Yellow (needs discipline)
  61-75 Orange (cashflow stress) | 76-100 Red (high stress)
"""
from __future__ import annotations
import pandas as pd

ZONES = [
    (0, 30, "Blue", "🔵", "Wealth growing"),
    (31, 45, "Green", "🟢", "Stable"),
    (46, 60, "Yellow", "🟡", "Needs discipline"),
    (61, 75, "Orange", "🟠", "Cashflow stress"),
    (76, 100, "Red", "🔴", "High financial stress"),
]

# Extra-income allocation rules by zone (% -> where each rupee should go)
EXTRA_INCOME_RULES = {
    "Red":    {"High-interest debt": 60, "Emergency buffer": 25, "Upcoming expenses": 10, "Small reward": 5},
    "Orange": {"High-interest debt": 40, "Emergency buffer": 30, "Upcoming expenses": 20, "Small reward": 10},
    "Yellow": {"Emergency buffer": 40, "High-interest debt": 20, "Investments/goals": 25, "Small reward": 15},
    "Green":  {"Investments/goals": 50, "Emergency buffer": 20, "Upcoming expenses": 15, "Small reward": 15},
    "Blue":   {"Investments/goals": 60, "Goals/tax planning": 20, "Upcoming expenses": 10, "Small reward": 10},
}


def _clip(x): return float(max(0.0, min(1.0, x)))


def has_insurance(df: pd.DataFrame) -> bool:
    return bool((df["category"].isin(["Insurance"])).any())


def stress_score(m: dict, df: pd.DataFrame, upcoming_gap: float = 0.0) -> dict:
    """Compute the 0-100 stress score (high = bad) + zone, with a factor breakdown."""
    income = m["income"] or 1

    # --- EMI burden (25) ---
    dti = m["dti"]
    emi_f = 1.0 if dti > 0.50 else 0.8 if dti > 0.40 else 0.5 if dti > 0.30 else 0.2
    # --- Credit-card dependency (20) ---
    card_ratio = m["cc_revolving_balance"] / income
    card_f = 1.0 if card_ratio > 0.25 else 0.75 if card_ratio > 0.15 else 0.4 if card_ratio > 0.05 else 0.1
    # --- Monthly cashflow gap (20) ---
    sr = m["savings_rate"]
    gap_f = 1.0 if sr < 0 else 0.75 if sr < 0.05 else 0.4 if sr < 0.10 else 0.15
    # --- Emergency fund weakness (15) ---
    em = m["emergency_months"]
    ef_f = 1.0 if em < 1 else 0.6 if em < 3 else 0.3 if em < 6 else 0.0
    # --- Future-expense readiness (10) ---
    fut_f = 1.0 if upcoming_gap > 0 else 0.3  # 0.3 = no plan on record
    # --- Savings discipline (5) ---
    disc_f = 1.0 if sr < 0.05 else 0.6 if sr < 0.10 else 0.2
    # --- Insurance/protection gap (5) ---
    ins_f = 0.2 if has_insurance(df) else 1.0

    factors = {
        "EMI burden":            (25, emi_f),
        "Credit-card dependency":(20, card_f),
        "Cashflow gap":          (20, gap_f),
        "Emergency-fund gap":    (15, ef_f),
        "Future-expense risk":   (10, fut_f),
        "Savings discipline":    (5,  disc_f),
        "Protection gap":        (5,  ins_f),
    }
    score = round(sum(w * f for w, f in factors.values()))
    score = int(max(0, min(100, score)))

    zone, emoji, label = next((z, e, l) for lo, hi, z, e, l in ZONES if lo <= score <= hi)
    contributions = {k: round(w * f) for k, (w, f) in factors.items()}
    top_drivers = sorted(contributions.items(), key=lambda x: -x[1])[:3]

    return {
        "stress_score": score, "zone": zone, "zone_emoji": emoji, "zone_label": label,
        "factor_contributions": contributions,
        "top_drivers": [d[0] for d in top_drivers],
        "safe_to_spend": safe_to_spend(m),
    }


def safe_to_spend(m: dict) -> int:
    """Simple 'safe-to-spend' = income - fixed - essentials - a 10% forced-savings target."""
    forced_savings = 0.10 * m["income"]
    sts = m["income"] - m["fixed"] - m["essential"] - forced_savings
    return int(max(0, sts))


# ------------------------------------------------------- future expense planner
def plan_future_expense(m: dict, amount: float, months: int) -> dict:
    """The signature feature. 'I need Rs.X in N months' -> gap analysis + options."""
    required_monthly = amount / months
    current_surplus = max(0, m["income"] - m["fixed"] - m["essential"]
                          - m["debt_payment"] - m["discretionary"])
    # money we could realistically free up from 'wants' (assume 30% of discretionary is trimmable)
    trimmable = 0.30 * m["discretionary"]
    gap = required_monthly - current_surplus

    options = []
    if gap <= 0:
        verdict = "AFFORDABLE"
        options.append(f"You already have ~Rs.{int(current_surplus):,}/mo surplus — auto-transfer "
                       f"Rs.{int(required_monthly):,}/mo to a separate goal RD and you're set.")
    elif gap <= trimmable:
        verdict = "TIGHT_BUT_DOABLE"
        options += [
            f"Trim ~Rs.{int(gap):,}/mo from 'wants' (food delivery, shopping) to close the gap.",
            "Automate the saving on salary day so it happens before you spend.",
        ]
    else:
        verdict = "AT_RISK"
        options += [
            f"Cutting 'wants' frees ~Rs.{int(trimmable):,}/mo — still Rs.{int(gap-trimmable):,}/mo short.",
            f"DELAY: pushing the goal to {months+2} months drops the monthly need to "
            f"Rs.{int(amount/(months+2)):,}.",
            "SPLIT the payment if the biller allows instalments.",
            "AVOID the credit card unless you have a clear repayment plan — 42% APR turns "
            "Rs.50,000 into far more.",
        ]

    # month-by-month build plan
    schedule = []
    per_month = min(required_monthly, current_surplus + trimmable)
    running = 0.0
    for mo in range(1, months + 1):
        running += per_month
        schedule.append({"month": mo, "save": int(per_month), "cumulative": int(min(running, amount))})

    return {
        "amount": int(amount), "months": months,
        "required_monthly": int(required_monthly),
        "current_surplus": int(current_surplus),
        "trimmable": int(trimmable), "gap": int(max(0, gap)),
        "verdict": verdict, "options": options, "schedule": schedule,
    }


# --------------------------------------------------------- extra income allocator
def allocate_extra_income(zone: str, amount: float) -> dict:
    rules = EXTRA_INCOME_RULES.get(zone, EXTRA_INCOME_RULES["Yellow"])
    alloc = {k: int(round(amount * pct / 100)) for k, pct in rules.items()}
    return {"amount": int(amount), "zone": zone, "rules_pct": rules, "allocation": alloc}


# ------------------------------------------------------------- recovery plans
def recovery_plan(zone: str, m: dict) -> dict:
    """Zone-aware 30 / 90 / 365-day plans. Debt -> emergency -> protection -> invest."""
    if zone in ("Red", "Orange"):
        d30 = [
            "Freeze new non-essential credit-card spend for 30 days.",
            "Pay every minimum due on time — avoid late-fee spirals.",
            "Set a weekly grocery + 'wants' cash limit.",
            "Park even Rs.2,000-5,000 as a starter emergency buffer.",
        ]
        d90 = [
            "Build a 1-month emergency buffer in a liquid/sweep account.",
            "Attack the highest-interest debt (credit card) with every spare rupee.",
            "Create sinking funds for known upcoming expenses (school, festival, medical).",
            "Cancel half of unused subscriptions.",
        ]
        d365 = [
            "Reach a 3-month emergency fund.",
            "Clear revolving credit-card debt entirely.",
            "Add term + health insurance if you have dependents.",
            "Start a small SIP ONLY after debt pressure is controlled.",
        ]
        goal = "Stop the leak, then recover. Investing comes later."
    elif zone == "Yellow":
        d30 = ["Automate a fixed transfer to savings on salary day.",
               "Cap discretionary at 30% of income.",
               "List all upcoming 6-month expenses and pre-fund them monthly."]
        d90 = ["Grow emergency fund toward 3 months.",
               "Start a modest SIP/RD (Rs.3,000-5,000).",
               "Ensure basic health cover is in place."]
        d365 = ["Hit a 3-6 month emergency fund.",
                "Step up SIP as debt reduces.",
                "Set named goals: child education, travel, retirement."]
        goal = "Build the safety net, then begin steady investing."
    else:  # Green / Blue
        d30 = ["Review asset allocation and top up SIPs.",
               "Confirm term + health cover matches your income.",
               "Automate goal-based investing."]
        d90 = ["Diversify across equity/debt for your horizon.",
               "Optimise tax (80C/80D, PPF).",
               "Rebalance if any goal is off-track."]
        d365 = ["Track net worth yearly.",
                "Plan long-term goals (retirement corpus).",
                "Optimise portfolio returns and tax efficiency."]
        goal = "Optimise and grow. You've earned the wealth-building stage."
    return {"zone": zone, "goal": goal, "day_30": d30, "day_90": d90, "day_365": d365}


# --------------------------------------------------------- timeline simulator
def simulate_journey(m: dict, df: pd.DataFrame, extra_monthly_saving: float) -> dict:
    """
    Your Case-3 hook: 'with NO salary increase, if I follow discipline, how long to
    reach the next zones?' Forward-simulate emergency fund + debt paydown month by
    month and record when the zone improves.
    """
    income = m["income"]
    fixed, essential = m["fixed"], m["essential"]
    liquid = m["liquid_savings"]
    cc_balance = m["cc_revolving_balance"]
    cc_monthly_rate = m["cc_apr"] / 12
    monthly_essential_burn = fixed + essential

    # baseline monthly surplus + the extra freed by discipline
    base_surplus = max(0, income - fixed - essential - m["debt_payment"] - m["discretionary"])
    monthly_free = base_surplus + extra_monthly_saving

    transitions, milestones = [], []
    prev_zone = stress_score(m, df)["zone"]
    sim_m = dict(m)  # shallow copy we mutate

    for month in range(1, 61):  # up to 5 years
        # 1) attack credit-card debt first
        pay = monthly_free
        if cc_balance > 0:
            interest = cc_balance * cc_monthly_rate
            cc_balance = max(0, cc_balance + interest - pay)
            leftover = max(0, pay - (interest + m["cc_revolving_balance"]))  # rough
            to_liquid = 0 if cc_balance > 0 else max(0, pay - interest)
        else:
            to_liquid = pay
        # 2) once debt gone, build emergency fund
        liquid += to_liquid
        em_months = liquid / monthly_essential_burn if monthly_essential_burn else 0

        # recompute a simplified stress with improved numbers
        sim_m["emergency_months"] = round(em_months, 1)
        sim_m["cc_revolving_balance"] = round(cc_balance)
        sim_m["cc_annual_interest"] = round(cc_balance * m["cc_apr"])
        sim_m["liquid_savings"] = round(liquid)
        sim_m["savings_rate"] = min(0.30, m["savings_rate"] + extra_monthly_saving / income)
        z = stress_score(sim_m, df)["zone"]

        if z != prev_zone:
            transitions.append({"month": month, "from": prev_zone, "to": z,
                                "emergency_months": round(em_months, 1),
                                "cc_balance": round(cc_balance)})
            prev_zone = z
        if cc_balance == 0 and not any(x.get("tag") == "debtfree" for x in milestones):
            milestones.append({"month": month, "tag": "debtfree",
                               "text": "Credit-card debt cleared"})
        if em_months >= 3 and not any(x.get("tag") == "ef3" for x in milestones):
            milestones.append({"month": month, "tag": "ef3",
                               "text": "3-month emergency fund reached"})

    return {"extra_monthly_saving": int(extra_monthly_saving),
            "monthly_free": int(monthly_free),
            "transitions": transitions, "milestones": milestones,
            "final_zone": prev_zone}


if __name__ == "__main__":
    import pandas as pd
    from analytics_engine import compute_metrics
    df = pd.read_csv("data/transactions.csv", parse_dates=["txn_date"])
    m = compute_metrics(df)

    ss = stress_score(m, df, upcoming_gap=11667)
    print(f"STRESS: {ss['stress_score']}/100  {ss['zone_emoji']} {ss['zone']} ({ss['zone_label']})")
    print("Top drivers:", ss["top_drivers"])
    print("Safe-to-spend:", f"Rs.{ss['safe_to_spend']:,}")

    print("\n--- Future expense: Rs.50,000 in 3 months ---")
    fe = plan_future_expense(m, 50000, 3)
    print(f"need Rs.{fe['required_monthly']:,}/mo | surplus Rs.{fe['current_surplus']:,} | "
          f"gap Rs.{fe['gap']:,} | verdict {fe['verdict']}")
    for o in fe["options"]: print("  -", o)

    print("\n--- Extra income Rs.20,000 allocation ---")
    print(allocate_extra_income(ss["zone"], 20000)["allocation"])

    print("\n--- Journey with Rs.8,000/mo extra discipline ---")
    j = simulate_journey(m, df, 8000)
    for t in j["transitions"]:
        print(f"  Month {t['month']:>2}: {t['from']} -> {t['to']}")
    print("  final zone:", j["final_zone"])
