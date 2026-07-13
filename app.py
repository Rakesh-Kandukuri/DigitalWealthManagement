"""
app.py — AI Financial Wellness Coach  (v4)
==========================================
For IDBI-style retail customers. Pick a customer (Red/Orange/Green) and see a
coherent story: where they stand → why → what to do → how it improves.

  🏠 Home     : the coach (with a talking avatar + voice), one dropdown for all
                questions, the zone, safe-to-spend, salary split, 3 actions.
  📊 Details  : the same customer explained in depth, every chart labelled in
                plain words.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

import pandas as pd
import streamlit as st
import plotly.graph_objects as go
import plotly.express as px
import streamlit.components.v1 as components

from personas import PERSONAS, generate_for
from analytics_engine import (compute_metrics, generate_nudges, monthly_frame,
                              category_breakdown, detect_subscriptions)
from ml_models import forecast_next_month_spend, segment_customer
from stress_engine import (stress_score, plan_future_expense, allocate_extra_income,
                           recovery_plan, simulate_journey)
from rag_advisor import WealthAdvisor
from avatar_component import avatar_html
from intake import DEFAULTS, apply_intake, upcoming_gap, data_confidence

st.set_page_config(page_title="AI Financial Wellness Coach", page_icon="🧑‍💼", layout="wide")
ZONE_HEX = {"Red": "#f85149", "Orange": "#f0883e", "Yellow": "#d29922",
            "Green": "#3fb950", "Blue": "#58a6ff"}

# ---- optional: paste a free Gemini key to turn the coach into LIVE AI ----
with st.sidebar:
    st.markdown("### 🧠 Live AI answers")
    st.caption("Coach answers are rule-based by default. Paste a FREE Gemini key "
               "(aistudio.google.com) to get real AI, grounded in your bank's products.")
    _key = st.text_input("Gemini API key", type="password", placeholder="AIza…")
    if _key:
        os.environ["GEMINI_API_KEY"] = _key
        st.success("Live AI enabled (Gemini).")
    st.caption("First run once: pip install -r requirements-optional.txt")
    st.divider()
    st.caption("On Google Cloud, swap browser voice for Cloud Text-to-Speech "
               "for reliable Hindi / Telugu / Tamil.")

# ------------------------------------------------------------------- data
@st.cache_data
def load_tx(key):
    return generate_for(key)

@st.cache_resource
def get_advisor():
    kb = os.path.join(os.path.dirname(__file__), "data", "products", "knowledge_base.md")
    return WealthAdvisor(kb)

# ---- customer picker (like a login: each customer sees their own data) ----
st.title("🧑‍💼 AI Financial Wellness Coach")
labels = {f"{PERSONAS[k]['name']} — {PERSONAS[k]['city']} ({PERSONAS[k]['zone_hint']} zone)": k
          for k in ["ORANGE", "GREEN", "RED"]}
pick = st.selectbox("👤  Signed in as (demo: switch customer to compare profiles)",
                    list(labels.keys()))
CKEY = labels[pick]
CFG = PERSONAS[CKEY]
FIRST = CFG["name"].split()[0]

# reset per-customer session state when the customer changes
if st.session_state.get("_ckey") != CKEY:
    st.session_state["_ckey"] = CKEY
    st.session_state["intake"] = dict(DEFAULTS)
    st.session_state.pop("coach_msg", None)

df = load_tx(CKEY)
m_base = compute_metrics(df, CFG)
m = apply_intake(m_base, st.session_state["intake"])
nudges = generate_nudges(m, df)
fc = forecast_next_month_spend(df)
seg = segment_customer(m)
ss = stress_score(m, df, upcoming_gap=upcoming_gap(m))
conf = data_confidence(st.session_state["intake"])
advisor = get_advisor()

st.markdown("""
<style>
.coach{background:#16273a;border-radius:16px;padding:16px 18px;}
.coachmsg{font-size:16px;line-height:1.5;color:#e6edf3;margin:0;}
.zonechip{display:inline-flex;align-items:center;gap:8px;padding:7px 18px;border-radius:22px;font-weight:600;font-size:16px;}
.safebig{font-size:40px;font-weight:700;margin:2px 0 0;}
.muted{color:#8b949e;font-size:13px;margin:0;}
.act{background:#161b22;border-radius:10px;padding:12px 16px;margin-bottom:8px;font-size:16px;}
.why{background:#12202e;border-left:3px solid #f0883e;border-radius:8px;padding:10px 14px;font-size:14px;color:#c9d1d9;}
</style>""", unsafe_allow_html=True)


def coach_greeting():
    driver = ss["top_drivers"][0].lower() if ss["top_drivers"] else "your spending"
    return (f"Namaste {FIRST} 👋  You're in the {ss['zone']} zone — mostly because of {driver}. "
            f"You can safely spend ₹{ss['safe_to_spend']:,} this month. Shall we work on it together?")

if "coach_msg" not in st.session_state:
    st.session_state["coach_msg"] = coach_greeting()

def set_coach(msg): st.session_state["coach_msg"] = msg

tab_home, tab_details = st.tabs(["🏠  Home", "📊  Details"])

# =====================================================================
# HOME
# =====================================================================
with tab_home:
    left, right = st.columns([1.05, 1])
    with left:
        st.markdown(f"<div class='coach'><p class='coachmsg'>🧑‍💼 &nbsp;{st.session_state['coach_msg']}</p></div>",
                    unsafe_allow_html=True)
        components.html(avatar_html(st.session_state["coach_msg"]), height=225)

        eng = advisor.advise(m, seg, fc, nudges).get("engine", "")
        st.caption(f"🧠 Answers use RAG (your bank's real products) · engine: **{eng}**")

        st.markdown("**What do you need help with?**")
        choice = st.selectbox(" ", ["— choose —", "💬 Ask a question", "📅 Plan a big expense",
                                    "🧩 Add my other accounts", "📈 How do I improve?"],
                              label_visibility="collapsed")

        if choice == "💬 Ask a question":
            common = st.selectbox("Common questions",
                                  ["Type my own…", "Why am I stressed about money?",
                                   "How do I get out of credit card debt?",
                                   "Can I afford a ₹60,000 phone on EMI?",
                                   "Should I start investing now?"])
            q = st.text_input("Your question", "") if common == "Type my own…" else common
            if st.button("Ask the coach", type="primary") and q:
                out = advisor.advise(m, seg, fc, nudges, question=q)
                set_coach(out["answer"]); st.rerun()

        elif choice == "📅 Plan a big expense":
            st.caption("Checks if a known upcoming cost (school fee, medical, trip) is affordable, "
                       "and how much to save monthly — so you're not forced onto the credit card.")
            c1, c2 = st.columns(2)
            amt = c1.number_input("I will need (₹)", 5000, 1000000,
                                  int(m.get("upcoming_expense") or 50000), step=5000)
            mth = c2.number_input("In how many months?", 1, 24, int(m.get("upcoming_months") or 3))
            if st.button("Check if I'm ready", type="primary"):
                fe = plan_future_expense(m, amt, mth)
                verdict = {"AFFORDABLE": "🟢 You're ready.", "TIGHT_BUT_DOABLE": "🟡 Tight, but doable.",
                           "AT_RISK": "🔴 Not ready yet."}[fe["verdict"]]
                set_coach(f"For ₹{fe['amount']:,} in {fe['months']} months you'd save "
                          f"₹{fe['required_monthly']:,}/month, but you can spare ₹{fe['current_surplus']:,}. "
                          f"{verdict} {fe['options'][0]}")
                st.rerun()

        elif choice == "🧩 Add my other accounts":
            st.caption("This bank sees only this account. Cash, other banks and other cards are "
                       "invisible — add them for a TRUE report.")
            ink = dict(st.session_state["intake"])
            g1, g2 = st.columns(2)
            ink["cash_spend"] = g1.number_input("Cash I spend / month (₹)", 0, 500000, int(ink.get("cash_spend", 0)), step=1000)
            ink["external_emi"] = g2.number_input("EMI at another bank (₹)", 0, 500000, int(ink.get("external_emi", 0)), step=1000)
            ink["other_card_outstanding"] = g1.number_input("Other card owed (₹)", 0, 2000000, int(ink.get("other_card_outstanding", 0)), step=1000)
            ink["external_savings"] = g2.number_input("Savings kept elsewhere (₹)", 0, 5000000, int(ink.get("external_savings", 0)), step=1000)
            if st.button("Update my report", type="primary"):
                for k in ["income", "emi", "cards", "cash", "savings", "upcoming"]:
                    ink[f"_confirmed_{k}"] = True
                st.session_state["intake"] = ink
                set_coach(f"Thanks {FIRST} — added. Your picture is now "
                          f"{data_confidence(ink)['score']}% complete; your zone on the right has updated.")
                st.rerun()

        elif choice == "📈 How do I improve?":
            st.caption("Even with NO salary raise, steady saving moves you up the zones. "
                       "This shows your path and roughly when you'd get there.")
            extra = st.slider("If I save this much extra each month (₹)", 0, 30000, 8000, step=1000)
            if st.button("Show my path", type="primary"):
                jr = simulate_journey(m, df, extra)
                path = " → ".join([ss["zone"]] + [t["to"] for t in jr["transitions"]]) or ss["zone"]
                when = f" You'd reach {jr['transitions'][0]['to']} in about {jr['transitions'][0]['month']} months." if jr["transitions"] else ""
                set_coach(f"With ₹{extra:,}/month of discipline and no salary rise, your path is {path}.{when} "
                          "Small steps, every month — that's how it works.")
                st.rerun()

    with right:
        st.markdown(f"<div class='zonechip' style='background:{ZONE_HEX[ss['zone']]}22;"
                    f"color:{ZONE_HEX[ss['zone']]}'>{ss['zone_emoji']} {ss['zone']} — {ss['zone_label']}</div>",
                    unsafe_allow_html=True)
        st.markdown("<p class='muted' style='margin-top:12px'>Safe to spend this month</p>", unsafe_allow_html=True)
        st.markdown(f"<p class='safebig'>₹{ss['safe_to_spend']:,}</p>", unsafe_allow_html=True)
        st.markdown(f"<div class='why'>Why {ss['zone']}? Mainly <b>{', '.join(ss['top_drivers'])}</b>. "
                    f"Do the 3 actions below, then open “How do I improve?” to see your path up.</div>",
                    unsafe_allow_html=True)
        if conf["unknown"]:
            st.caption(f"📊 Picture {conf['score']}% complete — add other accounts (left) for a true number.")

        st.markdown(f"<p class='muted' style='margin-top:12px'>Your ₹{m['income']:,} salary goes to:</p>",
                    unsafe_allow_html=True)
        parts = {"Loans": m["fixed"], "Living": m["essential"] + m.get("cash_spend", 0), "Wants": m["discretionary"]}
        tot = sum(parts.values()) or 1
        colors = {"Loans": "#8b949e", "Living": "#58a6ff", "Wants": "#d29922"}
        bar = "<div style='display:flex;height:30px;border-radius:9px;overflow:hidden'>"
        for k, v in parts.items():
            bar += f"<div style='width:{v/tot*100:.0f}%;background:{colors[k]}'></div>"
        st.markdown(bar + "</div>", unsafe_allow_html=True)
        st.markdown("<p style='font-size:13px;margin-top:6px'>" +
                    "  ".join(f"<span style='color:{colors[k]}'>■</span> {k} {v/tot*100:.0f}%"
                             for k, v in parts.items()) + "</p>", unsafe_allow_html=True)

        st.markdown("<p style='font-weight:600;margin:16px 0 8px'>✅ Do these 3 today</p>", unsafe_allow_html=True)
        for n in nudges[:3]:
            st.markdown(f"<div class='act'>✅ {n['title']}</div>", unsafe_allow_html=True)

# =====================================================================
# DETAILS
# =====================================================================
with tab_details:
    st.caption(f"Everything below is about **{CFG['name']}** — the same person as the Home screen, "
               "explained in depth.")
    ccol = "#f85149" if conf["score"] < 55 else "#d29922" if conf["score"] < 85 else "#3fb950"
    st.markdown(f"<span style='color:{ccol};font-weight:600'>Data completeness: {conf['score']}% "
                f"({conf['label']})</span> — we only see this bank's account.", unsafe_allow_html=True)
    st.progress(conf["score"] / 100)

    st.divider()
    st.markdown("### 🚦 Money health — what the score means")
    st.markdown("Your **Financial Stress Score** runs **0–100 (higher = more stressed)**. It's built from "
                "7 things you can mostly control. The bars show which ones push your score up the most — "
                "so you know exactly what to fix first.")
    d1, d2, d3, d4 = st.columns(4)
    d1.metric("Stress score", f"{ss['stress_score']}/100", ss["zone"])
    d2.metric("You save", f"{int(m['savings_rate']*100)}%", "healthy ≥ 20%",
              delta_color="inverse" if m["savings_rate"] < 0.2 else "normal")
    d3.metric("Emergency fund", f"{max(0,m['emergency_months'])} mo", "healthy 3–6",
              delta_color="inverse" if m["emergency_months"] < 3 else "normal")
    d4.metric("Loan burden (EMIs/income)", f"{int(m['dti']*100)}%", "safe < 40%",
              delta_color="inverse" if m["dti"] > 0.4 else "normal")
    fac = pd.DataFrame([{"what raises your stress": k, "points": v}
                        for k, v in ss["factor_contributions"].items()]).sort_values("points")
    figf = px.bar(fac, x="points", y="what raises your stress", orientation="h", color="points",
                  color_continuous_scale=["#3fb950", "#d29922", "#f85149"])
    figf.update_layout(height=270, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                       font_color="#c9d1d9", margin=dict(l=10, r=10, t=6, b=6),
                       coloraxis_showscale=False, yaxis_title="", xaxis_title="stress points (higher = worse)")
    st.plotly_chart(figf, use_container_width=True)

    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        st.markdown("### 📤 Where the money went — last 30 days")
        st.caption("Your biggest spending categories last month. 'Wants' (orange) is what you control most.")
        cat = category_breakdown(df, months=1).head(8)
        figp = px.bar(cat.sort_values("spend"), x="spend", y="category", orientation="h",
                      color="super_category", color_discrete_map={"FIXED": "#8b949e", "ESSENTIAL": "#58a6ff",
                                                                   "DISCRETIONARY": "#f0883e", "FINANCIAL": "#a371f7"})
        figp.update_layout(height=340, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                           font_color="#c9d1d9", margin=dict(l=10, r=10, t=6, b=6),
                           legend=dict(orientation="h", y=-0.2), xaxis_title="₹ spent")
        st.plotly_chart(figp, use_container_width=True)
    with c2:
        st.markdown("### 📈 Income vs spending — last 6 months + next-month forecast")
        st.caption("Green = money in, red = money out, for the LAST 6 months. The orange star is next "
                   "month's predicted 'wants' spend — we warn you before you overspend.")
        mf = monthly_frame(df)
        hx = [d.strftime("%b %Y") for d in mf["month"]]
        fig2 = go.Figure()
        fig2.add_bar(x=hx, y=mf["income"], name="Money in", marker_color="#3fb950")
        fig2.add_bar(x=hx, y=mf["total_spend"], name="Money out", marker_color="#f85149")
        fig2.add_scatter(x=["Next month"], y=[fc["forecast"]], name="Forecast (wants)",
                         mode="markers+text", text=[f"₹{fc['forecast']:,}"], textposition="top center",
                         marker=dict(color="#f0883e", size=16, symbol="star"))
        fig2.update_layout(height=340, barmode="group", paper_bgcolor="rgba(0,0,0,0)",
                           plot_bgcolor="rgba(0,0,0,0)", font_color="#c9d1d9",
                           margin=dict(l=10, r=10, t=6, b=6), legend=dict(orientation="h", y=-0.2))
        st.plotly_chart(fig2, use_container_width=True)

    st.divider()
    st.markdown("### 📅 Plan a big upcoming expense")
    st.markdown("*Real use:* tells you whether a known future cost is affordable and exactly how much to "
                "set aside each month — so a school fee or medical bill doesn't push you onto a 42% credit card.")
    p1, p2 = st.columns(2)
    amt = p1.number_input("I will need (₹)", 5000, 1000000, int(m.get("upcoming_expense") or 50000), step=5000, key="dA")
    mth = p2.slider("In how many months?", 1, 24, int(m.get("upcoming_months") or 3), key="dM")
    fe = plan_future_expense(m, amt, mth)
    q1, q2, q3 = st.columns(3)
    q1.metric("Save per month", f"₹{fe['required_monthly']:,}")
    q2.metric("You can spare now", f"₹{fe['current_surplus']:,}")
    q3.metric("Shortfall", f"₹{fe['gap']:,}", delta_color="inverse")
    for o in fe["options"]:
        st.markdown(f"- {o}")

    st.divider()
    st.markdown("### 🚀 Your journey — discipline without a salary raise")
    st.markdown("*Real use:* the motivation. It proves that steady monthly saving — with **no pay rise** — "
                "moves you up the zones, and roughly when. Move the slider to see it.")
    j1, j2 = st.columns(2)
    with j1:
        extra = st.slider("Redirect to savings each month (₹)", 0, 30000, 8000, step=1000, key="dE")
        jr = simulate_journey(m, df, extra)
        if jr["transitions"]:
            line = f"{ss['zone_emoji']} {ss['zone']}"
            for t in jr["transitions"]:
                e = {"Red": "🔴", "Orange": "🟠", "Yellow": "🟡", "Green": "🟢", "Blue": "🔵"}[t["to"]]
                line += f"  →  {e} {t['to']} (month {t['month']})"
            st.markdown(line)
            for msn in jr["milestones"]:
                st.markdown(f"- 🎯 Month {msn['month']}: {msn['text']}")
        else:
            st.info("Increase the amount to see your zone improve.")
        st.success(f"Reaches {jr['final_zone']} within 5 years — with no salary rise.")
    with j2:
        st.markdown("**If you get extra income, where should it go?**")
        st.caption(f"Zone-aware for {ss['zone']}: stress-reduction before lifestyle. Enjoy — within a safe limit.")
        ei = st.number_input("Extra income this month (₹)", 0, 500000, 20000, step=5000, key="dEI")
        alloc = allocate_extra_income(ss["zone"], ei)
        adf = pd.DataFrame({"where": list(alloc["allocation"]), "amount": list(alloc["allocation"].values())})
        figa = px.bar(adf, x="amount", y="where", orientation="h", color="where",
                      color_discrete_sequence=["#f85149", "#3fb950", "#58a6ff", "#a371f7"])
        figa.update_layout(height=240, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                           font_color="#c9d1d9", margin=dict(l=10, r=10, t=6, b=6),
                           showlegend=False, yaxis_title="", xaxis_title="₹")
        st.plotly_chart(figa, use_container_width=True)

    with st.expander("📋 Your 30 / 90 / 365-day recovery plan"):
        rp = recovery_plan(ss["zone"], m)
        st.markdown(f"**Goal for your zone:** {rp['goal']}")
        a, b, c = st.columns(3)
        with a:
            st.markdown("**Next 30 days**")
            for x in rp["day_30"]:
                st.markdown(f"- {x}")
        with b:
            st.markdown("**Next 90 days**")
            for x in rp["day_90"]:
                st.markdown(f"- {x}")
        with c:
            st.markdown("**Next 12 months**")
            for x in rp["day_365"]:
                st.markdown(f"- {x}")
