#!/usr/bin/env bash
# One-command launch. Generates fresh data if missing, then starts the app.
set -e
[ -f data/transactions.csv ] || python3 src/data_generator.py
streamlit run app.py
