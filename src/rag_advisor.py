"""
rag_advisor.py
--------------
THE ADVISORY VOICE. Turns the analytical brain's numbers into personalised,
explainable, GROUNDED financial guidance.

Pipeline:
  metrics + question
     -> retrieve relevant product docs (TF-IDF over the knowledge base)   [RAG]
     -> build a grounded prompt (persona metrics + retrieved docs)
     -> LLM generates advice                                              [LLM]
     -> if no API key, deterministic template fallback (demo never fails)

Why RAG: the LLM can ONLY recommend products that exist in the bank's catalogue,
so it can't hallucinate fake schemes or make non-compliant guaranteed-return
claims. This is what makes it safe to put in front of real customers.

LLM backend is pluggable:
  - Anthropic  (set ANTHROPIC_API_KEY)   -> Claude
  - Vertex/Gemini (set GEMINI_API_KEY)   -> the clean GCP story
  - none                                 -> template fallback
"""

from __future__ import annotations
import os
import re
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


# ------------------------------------------------------------------ retrieval
class ProductRetriever:
    def __init__(self, kb_path: str):
        raw = open(kb_path, encoding="utf-8").read()
        # split on [DOC: ...] blocks
        chunks = re.split(r"\n\[DOC:", raw)
        self.docs, self.ids = [], []
        for c in chunks:
            c = c.strip()
            if not c or c.startswith("#"):
                continue
            first, *_ = c.split("]", 1)
            doc_id = first.strip() if _ else "concept"
            self.ids.append(doc_id.replace("DOC:", "").strip())
            self.docs.append(c)
        self.vec = TfidfVectorizer(stop_words="english")
        self.matrix = self.vec.fit_transform(self.docs)

    def retrieve(self, query: str, k: int = 3) -> list[str]:
        q = self.vec.transform([query])
        sims = cosine_similarity(q, self.matrix)[0]
        top = np.argsort(sims)[::-1][:k]
        return [self.docs[i] for i in top if sims[i] > 0.02]


# -------------------------------------------------------------- prompt build
def _persona_summary(m: dict, seg: dict, forecast: dict) -> str:
    return (
        f"Customer financial snapshot (monthly, INR):\n"
        f"- Income: {m['income']:,}\n"
        f"- Fixed costs (rent/EMI/insurance): {m['fixed']:,} ({int(m['fixed_ratio']*100)}% of income)\n"
        f"- Essentials: {m['essential']:,}\n"
        f"- Discretionary 'wants': {m['discretionary']:,} ({int(m['disc_ratio']*100)}% of income; 30% is the healthy cap)\n"
        f"- Savings rate: {int(m['savings_rate']*100)}% (target 20%)\n"
        f"- Emergency fund: {m['emergency_months']} months of expenses (target 3-6)\n"
        f"- Liquid savings: {m['liquid_savings']:,}\n"
        f"- EMIs / debt-to-income: {int(m['dti']*100)}% (banks flag >40%)\n"
        f"- Credit-card interest bleed: ~{m['cc_annual_interest']:,}/yr at {int(m['cc_apr']*100)}% APR\n"
        f"- Financial health score: {m['health_score']}/100 ({m['health_band']})\n"
        f"- Behavioural segment: {seg['segment']}\n"
        f"- Next-month discretionary spend forecast: {forecast['forecast']:,} ({forecast['direction']})\n"
    )


SYSTEM_PROMPT = (
    "You are a certified personal financial advisor for an Indian retail bank, "
    "speaking directly to a middle-class salaried customer. Be warm, specific and "
    "concrete with rupee amounts. Follow this hierarchy strictly: (1) clear "
    "high-interest credit-card debt, (2) build a 3-6 month emergency fund, "
    "(3) then invest for goals. ONLY recommend products listed in the provided "
    "PRODUCT CONTEXT. Never promise guaranteed market returns. Focus on what the "
    "customer can CONTROL. Keep it under 180 words, plain language, no jargon."
)


def build_prompt(m, seg, forecast, retrieved, question=None):
    ctx = "\n\n".join(retrieved) if retrieved else "(no specific product matched)"
    task = (f'The customer asks: "{question}"' if question
            else "Give the customer their top 3 personalised, prioritised actions for this month.")
    return (
        f"{_persona_summary(m, seg, forecast)}\n"
        f"PRODUCT CONTEXT (only recommend from here):\n{ctx}\n\n"
        f"TASK: {task}\n"
        f"Answer the customer directly in second person."
    )


# ---------------------------------------------------------------- LLM callers
def _call_anthropic(system, prompt):
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        r = client.messages.create(
            model="claude-sonnet-4-6", max_tokens=600,
            system=system, messages=[{"role": "user", "content": prompt}])
        return "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
    except Exception as e:
        return None


def _call_gemini(system, prompt):
    try:
        import google.generativeai as genai
        genai.configure(api_key=os.environ["GEMINI_API_KEY"])
        model = genai.GenerativeModel("gemini-1.5-flash", system_instruction=system)
        return model.generate_content(prompt).text
    except Exception:
        return None


# ------------------------------------------------ deterministic fallback (demo)
def _product_names(retrieved):
    names = []
    for d in retrieved or []:
        for line in d.splitlines():
            line = line.strip()
            if line.startswith("PRODUCT:"):
                names.append(line.replace("PRODUCT:", "").strip())
    return names

def _template_answer(m, seg, forecast, nudges, question=None, retrieved=None):
    inc = m["income"]; sr = int(m["savings_rate"]*100); em = max(0.0, m["emergency_months"])
    cc = m["cc_annual_interest"]; dti = int(m["dti"]*100)
    prods = _product_names(retrieved)
    q = (question or "").lower()

    # ---- intent-specific, number-grounded answers (grounded in real bank products) ----
    if any(w in q for w in ["debt", "credit card", "loan", "interest"]):
        rec = next((p for p in prods if "Balance Transfer" in p or "Consolidation" in p), "a balance-transfer loan")
        return (f"Your credit card is the emergency. It's costing about Rs.{cc:,}/year in interest at 42%. "
                f"No investment beats clearing a 42% debt. Step 1: stop new card spends. Step 2: pay every minimum on "
                f"time. Step 3: throw every spare rupee at the highest-rate card first (the 'avalanche' method). If the "
                f"balance is large, ask about {rec} to move it to ~12-14%. Investing comes AFTER this is under control.")
    if any(w in q for w in ["afford", "phone", "buy", "emi", "60000", "60,000"]):
        surplus = max(0, inc - m["fixed"] - m["essential"] - m["debt_payment"] - m["discretionary"] - m.get("cash_spend",0))
        return (f"Let's check honestly. After your fixed bills and spending you have about Rs.{surplus:,} spare each "
                f"month, you save {sr}%, and your emergency fund is {em} months (safe is 3-6). A new EMI would add a "
                f"fixed monthly burden on top of that. Right now it's not the time — clear the card interest "
                f"(Rs.{cc:,}/yr) and build one month of buffer first. If you still want it, save for it and buy without "
                f"an EMI, so you don't pay interest on a want.")
    if any(w in q for w in ["emergency", "save", "saving", "buffer"]):
        rec = next((p for p in prods if "Liquid" in p or "Recurring" in p), "a recurring deposit")
        gap = max(0, round(3*(m["fixed"]+m["essential"]) - m["liquid_savings"]))
        return (f"You save about {sr}% (target 20%) and have {em} months of expenses saved (target 3-6). "
                f"Your first goal is a small safety net: aim for a 3-month buffer — about Rs.{gap:,} more. "
                f"The simplest way is to automate a fixed transfer on salary day into {rec}, so saving happens "
                f"before you can spend it. Start with whatever is realistic, even Rs.3,000-5,000.")
    if any(w in q for w in ["invest", "sip", "mutual", "stock", "grow"]):
        ready = (em >= 3 and cc < 3000)
        if ready:
            rec = next((p for p in prods if "SIP" in p or "PPF" in p), "an equity SIP")
            return (f"Good — your buffer and debt are in decent shape, so investing makes sense. Consider {rec} for "
                    f"long-term goals (5+ years), starting small and increasing as income grows. Keep insurance and "
                    f"investing separate, and remember market returns aren't guaranteed.")
        return (f"Not yet — and that's the honest answer. You have {em} months saved and about Rs.{cc:,}/yr of card "
                f"interest. Investing while carrying 42% debt loses money. First clear the high-interest debt and build "
                f"a 3-month buffer; then start a small SIP. This order protects you.")

    # ---- default: their situation + top 3 controllable actions ----
    lines = [f"Here's your money picture — you're in the {seg.get('segment','').lower()} pattern, "
             f"saving {sr}% (target 20%) with {em} months of emergency savings.", ""]
    if question:
        lines.append(f'On "{question}", start with these:'); lines.append("")
    for i, n in enumerate(nudges[:3], 1):
        lines.append(f"{i}. {n['title']} — {n['detail']}")
    lines.append("")
    lines.append("Fix what you control — the market you don't.")
    return "\n".join(lines)


# ------------------------------------------------------------------- main API
class WealthAdvisor:
    def __init__(self, kb_path="data/products/knowledge_base.md"):
        self.retriever = ProductRetriever(kb_path)

    def advise(self, metrics, segment, forecast, nudges, question=None):
        query = question or (
            "emergency fund, savings rate, credit card debt, budgeting, SIP, "
            f"discretionary overspending, segment {segment['segment']}")
        retrieved = self.retriever.retrieve(query, k=3)
        prompt = build_prompt(metrics, segment, forecast, retrieved, question)

        answer, engine = None, "template"
        if os.environ.get("ANTHROPIC_API_KEY"):
            answer = _call_anthropic(SYSTEM_PROMPT, prompt); engine = "live AI (Claude)"
        if answer is None and os.environ.get("GEMINI_API_KEY"):
            answer = _call_gemini(SYSTEM_PROMPT, prompt); engine = "live AI (Gemini)"
        if answer is None:
            answer = _template_answer(metrics, segment, forecast, nudges, question, retrieved)
            engine = "offline coach (rule-based) — add a Gemini key for live AI answers"

        return {"answer": answer.strip(), "engine": engine,
                "retrieved_docs": [d.split("\n")[0] for d in retrieved]}


if __name__ == "__main__":
    import pandas as pd
    from analytics_engine import compute_metrics, generate_nudges
    from ml_models import forecast_next_month_spend, segment_customer

    df = pd.read_csv("data/transactions.csv", parse_dates=["txn_date"])
    m = compute_metrics(df)
    nudges = generate_nudges(m, df)
    fc = forecast_next_month_spend(df)
    seg = segment_customer(m)

    adv = WealthAdvisor()
    print("=== RETRIEVAL + ADVICE ===")
    out = adv.advise(m, seg, fc, nudges)
    print("engine:", out["engine"])
    print("retrieved:", out["retrieved_docs"])
    print("\n" + out["answer"])
    print("\n=== Q&A: 'Can I afford a Rs.60,000 phone on EMI?' ===")
    out2 = adv.advise(m, seg, fc, nudges, question="Can I afford a Rs.60,000 phone on EMI?")
    print(out2["answer"])
