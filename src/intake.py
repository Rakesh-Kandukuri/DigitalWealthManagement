"""
intake.py
---------
DATA-COMPLETENESS LAYER.

The bank only sees ITS OWN account. Before we generate a final report we must
explicitly ask about the blind spots — other income, EMIs paid from other banks,
other credit cards, cash spending, savings held elsewhere, and known upcoming
expenses (the user's "next 3 months"). Otherwise the report is confidently wrong.

This module:
  - defines the questions to ask (COMPLETENESS_QUESTIONS)
  - folds the answers into the metrics (apply_intake)
  - scores how complete the picture is (data_confidence)

Everything defaults to 0 / unknown, so the report still works if the user skips —
but it is clearly labelled "partial" until the blind spots are addressed.
"""
from __future__ import annotations

# Each question: key, prompt, kind, help. 'kind' drives the UI widget.
COMPLETENESS_QUESTIONS = [
    ("other_income", "Any income into OTHER accounts (2nd salary, spouse, rent, freelance)?",
     "money_monthly", "Monthly amount we can't see here."),
    ("external_emi", "Any loan/EMI paid from ANOTHER bank?",
     "money_monthly", "Total monthly EMI outside this account."),
    ("other_card_outstanding", "Any OTHER credit card with an outstanding balance?",
     "money_lump", "Amount currently owed on cards not linked here."),
    ("cash_spend", "Roughly how much do you spend in CASH each month?",
     "money_monthly", "Cash never appears on a statement — this is the biggest blind spot."),
    ("external_savings", "Savings / FD / emergency money kept ELSEWHERE?",
     "money_lump", "Liquid money in other banks or wallets."),
    ("upcoming_expense", "A big expense coming in the next 3 months? (school fee, medical, trip)",
     "money_lump", "One-off amount you'll need soon."),
    ("upcoming_months", "…in how many months?",
     "months", "When the expense above is due."),
    ("expected_salary_change", "Do you expect your salary to change soon?",
     "money_monthly_signed", "Monthly increase (+) or cut (−); leave 0 if no change."),
]

DEFAULTS = {k: 0 for k, *_ in COMPLETENESS_QUESTIONS}
DEFAULTS["upcoming_months"] = 3


def apply_intake(m: dict, ans: dict) -> dict:
    """
    Return a NEW metrics dict that folds in the user-declared, off-statement data,
    so the stress score / dashboards reflect the FULL picture, not just our bank.
    """
    a = {**DEFAULTS, **(ans or {})}
    m2 = dict(m)

    income = m["income"] + a["other_income"] + a["expected_salary_change"]
    external_emi = a["external_emi"]
    cash = a["cash_spend"]

    fixed = m["fixed"] + external_emi
    monthly_emi = m["monthly_emi"] + external_emi
    consumption = fixed + m["essential"] + m["discretionary"] + m["debt_payment"] + cash

    liquid = m["liquid_savings"] + a["external_savings"]
    cc_revolving = m["cc_revolving_balance"] + a["other_card_outstanding"]
    essential_burn = fixed + m["essential"] + cash

    m2["income"] = round(income)
    m2["fixed"] = round(fixed)
    m2["monthly_emi"] = round(monthly_emi)
    m2["dti"] = round(monthly_emi / income, 3) if income else 0
    m2["fixed_ratio"] = round(fixed / income, 3) if income else 0
    m2["disc_ratio"] = round(m["discretionary"] / income, 3) if income else 0
    m2["savings_rate"] = round((income - consumption) / income, 3) if income else 0
    m2["liquid_savings"] = round(liquid)
    m2["emergency_months"] = round(liquid / essential_burn, 1) if essential_burn else 0
    m2["cc_revolving_balance"] = round(cc_revolving)
    m2["cc_annual_interest"] = round(cc_revolving * m["cc_apr"])
    m2["cash_spend"] = round(cash)
    m2["upcoming_expense"] = round(a["upcoming_expense"])
    m2["upcoming_months"] = int(a["upcoming_months"] or 3)
    return m2


def upcoming_gap(m2: dict) -> float:
    """The monthly shortfall for the declared upcoming expense (feeds stress + planner)."""
    exp, mo = m2.get("upcoming_expense", 0), m2.get("upcoming_months", 3)
    if exp <= 0:
        return 0.0
    need = exp / max(1, mo)
    surplus = max(0, m2["income"] - m2["fixed"] - m2["essential"]
                 - m2["debt_payment"] - m2["discretionary"] - m2.get("cash_spend", 0))
    return max(0.0, need - surplus)


def data_confidence(ans: dict) -> dict:
    """
    How complete is the picture? Each addressed blind spot raises confidence.
    Returns a 0-100 score + label + the list of still-unknown areas.
    """
    a = {**DEFAULTS, **(ans or {})}
    checks = {
        "Other income": a["other_income"] != 0 or ans.get("_confirmed_income"),
        "External EMIs": a["external_emi"] != 0 or ans.get("_confirmed_emi"),
        "Other cards": a["other_card_outstanding"] != 0 or ans.get("_confirmed_cards"),
        "Cash spending": a["cash_spend"] != 0 or ans.get("_confirmed_cash"),
        "Savings elsewhere": a["external_savings"] != 0 or ans.get("_confirmed_savings"),
        "Upcoming expenses": a["upcoming_expense"] != 0 or ans.get("_confirmed_upcoming"),
    }
    answered = sum(1 for v in checks.values() if v)
    total = len(checks)
    # base 40% from our own bank data, +10% per blind spot addressed
    score = min(100, 40 + round(60 * answered / total))
    label = ("Bank data only" if answered == 0 else
             "Partial" if answered < total else "Full picture")
    unknown = [k for k, v in checks.items() if not v]
    return {"score": score, "label": label, "answered": answered,
            "total": total, "unknown": unknown}


if __name__ == "__main__":
    import pandas as pd
    from analytics_engine import compute_metrics
    from stress_engine import stress_score
    df = pd.read_csv("data/transactions.csv", parse_dates=["txn_date"])
    m = compute_metrics(df)

    print("BEFORE intake:")
    s0 = stress_score(m, df)
    print(f"  stress {s0['stress_score']} {s0['zone']} | savings {int(m['savings_rate']*100)}% | "
          f"emergency {m['emergency_months']}mo | dti {int(m['dti']*100)}%")
    print("  confidence:", data_confidence({}))

    # user reveals blind spots: 15k cash/mo, a 12k external car EMI, 50k school fee in 3 mo
    ans = {"cash_spend": 15000, "external_emi": 12000,
           "upcoming_expense": 50000, "upcoming_months": 3, "external_savings": 20000}
    m2 = apply_intake(m, ans)
    s1 = stress_score(m2, df, upcoming_gap=upcoming_gap(m2))
    print("\nAFTER intake (fuller, more honest picture):")
    print(f"  stress {s1['stress_score']} {s1['zone']} | savings {int(m2['savings_rate']*100)}% | "
          f"emergency {m2['emergency_months']}mo | dti {int(m2['dti']*100)}%")
    print("  confidence:", data_confidence(ans))
