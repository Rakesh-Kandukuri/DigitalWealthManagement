# 🧑‍💼 AI Financial Wellness Coach
### A Financial Stress Reliever for salaried middle-class families

> Normal wealth apps say *"invest more."*
> This one says *"breathe first, recover next, build wealth with discipline."*

It reads a customer's bank transactions, scores their **financial stress**, sorts
them into a traffic-light **zone** (🔴🟠🟡🟢🔵), plans upcoming expenses, builds
30/90/365-day recovery plans, and coaches them — **chat first**, with an **AI
avatar as the final delivery layer**.

---

## Interface order (chat-first, avatar-last)

1. 💬 **AI Coach Chat** — the primary interface (top of screen)
2. 🚦 **My Money Health** — stress score + zone + safe-to-spend
3. 📤 **Where My Salary Went** — plain-language breakdown
4. 📅 **Plan a Big Upcoming Expense** — the signature "₹50k in 3 months" planner
5. ✅ **Today's 3 Actions** — no theory, just three things
6. 🚀 **My Journey** — timeline simulator + extra-income allocator + recovery plan
7. 🧑‍💼 **Avatar** — the delivery face, wired **last**

---

## The Financial Stress Score (0–100, high = bad) → 5 zones

| Score | Zone | Meaning | Coach behaviour |
|------|------|---------|-----------------|
| 76–100 | 🔴 Red | High stress | Debt rescue / survival plan |
| 61–75 | 🟠 Orange | Cashflow stress | Budgeting + discipline |
| 46–60 | 🟡 Yellow | Needs discipline | Emergency fund + protection |
| 31–45 | 🟢 Green | Stable | SIP, goals, tax planning |
| 0–30 | 🔵 Blue | Wealth growing | Portfolio optimisation |

**Weights:** EMI burden 25 · Credit-card dependency 20 · Cashflow gap 20 ·
Emergency-fund gap 15 · Future-expense risk 10 · Savings discipline 5 ·
Protection gap 5.

---

## Signature features (all implemented & tested)

- **Future Expense Planner** — "I need ₹50,000 in 3 months" → required/month,
  current surplus, the gap, and options (trim / delay / split / avoid card).
- **Timeline Simulator** — "with ₹8,000/mo of discipline and **no salary raise**,
  you reach 🟢 Green in a few months, 🔵 Blue in ~13." Your motivational Case-3.
- **Extra-Income Allocator** — zone-aware (🔴 Red → 60% to debt, etc.).
- **30 / 90 / 365-day recovery plans** — debt → emergency → protection → invest.
- **Today's 3 Actions** + **Safe-to-spend** — for low-financial-literacy users.
- **AI Coach chat** grounded by **RAG** in the bank's real products (no
  hallucinated schemes, no guaranteed-return promises → SEBI-safe).

---

## What's inside

| File | Layer |
|---|---|
| `src/data_generator.py` | Rich transaction history for the hero customer (Rahul) |
| `src/data_multicustomer.py` | Shared 5-customer cohort (one per zone) for BQML |
| `src/analytics_engine.py` | Cash flow, savings rate, DTI, emergency fund, nudges |
| `src/stress_engine.py` | **Stress score, zones, planner, allocator, journey, recovery plans** |
| `src/ml_models.py` | Spend forecast + behavioural segmentation |
| `src/rag_advisor.py` | RAG retrieval + LLM (Claude/Gemini) + template fallback |
| `data/products/knowledge_base.md` | Bank product catalogue (RAG grounding) |
| `sql/bigquery_ml.sql` | BigQuery + BQML: SQL brain, `ARIMA_PLUS`, `KMEANS`, `LOGISTIC_REG` zones |
| `app.py` | Chat-first Streamlit UI, avatar last |

---

## Run it

```bash
pip install -r requirements.txt
python3 src/data_generator.py         # hero customer transactions
python3 src/data_multicustomer.py     # shared 5-customer cohort
streamlit run app.py                  # or ./run.sh
```

**Live LLM (optional):** `export ANTHROPIC_API_KEY=...` (Claude) or
`export GEMINI_API_KEY=...` (Gemini — the clean Google-Cloud story). Without a
key, a deterministic template coach runs so your demo never fails.

**Inspect engines from the terminal:**
```bash
PYTHONPATH=src python3 src/stress_engine.py   # score, zones, planner, journey
PYTHONPATH=src python3 src/analytics_engine.py
PYTHONPATH=src python3 src/ml_models.py
```

---



## Runnable both locally AND on Google Cloud

**Yes to both.** The app runs with zero cloud services (CSV + local pandas/sklearn +
template coach), and the same container deploys to Cloud Run.

### A) Run locally (2 minutes)
```bash
pip install -r requirements.txt
python3 src/data_generator.py        # hero customer data
python3 src/data_multicustomer.py    # 5-customer cohort
streamlit run app.py                 # opens on http://localhost:8501
```
Optional live LLM: `pip install -r requirements-optional.txt` then
`export GEMINI_API_KEY=...` (or `ANTHROPIC_API_KEY=...`). Without a key it uses a
built-in template coach, so it always works.

### B) Deploy to Google Cloud Run (one command)
```bash
gcloud auth login
gcloud config set project YOUR_PROJECT_ID
./deploy.sh YOUR_PROJECT_ID asia-south1
```
This builds the included `Dockerfile` and returns a public HTTPS URL to share with
your team. Free-tier friendly: `--min-instances 0` (scales to zero when idle),
1 vCPU / 1 GiB. Add a live LLM with `--set-env-vars GEMINI_API_KEY=xxxx`.
The container binds to Cloud Run's `$PORT` (verified) and self-generates its demo
data at build time.

### C) The Google Cloud data/ML layer (optional, for the full story)
`sql/bigquery_ml.sql` loads the CSVs into **BigQuery** and trains **BigQuery ML**
models (`ARIMA_PLUS` forecast, `KMEANS` + `LOGISTIC_REG` zones). Run it in the
BigQuery console or with the `bq` CLI. Use BigQuery **Sandbox** to stay free.

**What's wired vs. optional:** the running app uses local CSV + scikit-learn today.
BigQuery/BQML (the SQL) and Vertex AI/Gemini (an API key) are the documented scale
additions — drop-in, not rewrites.

---

## Chat vs Avatar (two modes) + avatar cost

The coach has a **mode toggle** at the top: **💬 Chat (read)** or **🧑‍💼 Avatar (listen)**.
The avatar speaks the *same* coach text — no separate logic.

**Avatar cost (you're on free tier):**
- 🟢 **₹0 now** — built-in browser text-to-speech + an animated SVG face
  (`src/avatar_component.py`). No GPU, no API key; already speaks Hindi/Telugu/Tamil.
- 🟡 **Free realistic head** — SadTalker / Wav2Lip / MuseTalk on free Google Colab
  or a HuggingFace Space (photo + audio → talking video). $0 software, needs a GPU.
- 🔴 **Paid real-time** — D-ID / HeyGen (~$20–30/mo). Only if you need photorealism.

**RAG vs Vertex AI (honest status):** RAG is **implemented and running** (TF-IDF
retrieval over the bank product KB, grounding the LLM). **Vertex AI is not wired
in code** — the Gemini path uses the Gemini Developer API; Vertex AI RAG Engine is
the documented scale path. Switching to Vertex AI is a config change if you want
the pure-Google-Cloud pitch.

---

## Data completeness — we ask before we finalize

The bank only sees **its own account**. Cash spending, a salary account
elsewhere, an EMI paid from another bank, or a second credit card are all
invisible — so a report built on that alone is confidently wrong.

Before the final report, the app runs an **intake step** (`src/intake.py`) that
explicitly asks about these blind spots, folds the answers into every metric, and
shows a **data-completeness badge** (Bank-data-only → Partial → Full picture).

Example: on this bank's data Rahul looks 🟡 Yellow (stress 51). Once he reveals
₹15k/mo cash spend, a ₹12k EMI at another bank, and a ₹50k fee due in 3 months,
the honest picture is 🟠 **Orange (66)**, savings rate **−32%** — the report
*changed because we asked*. The user can also **Skip**, and the report is then
clearly labelled "partial".

*Prototype. Educational guidance only, not investment advice.*
