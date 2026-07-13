#!/usr/bin/env bash
# One-command deploy to Google Cloud Run.
# Usage:  bash deploy.sh YOUR_PROJECT_ID [region]
set -euo pipefail
PROJECT="${1:?Pass your GCP project id: bash deploy.sh PROJECT_ID}"
REGION="${2:-asia-south1}"
SERVICE="wellness-coach"

echo ">> project=$PROJECT region=$REGION"
gcloud config set project "$PROJECT"
echo ">> enabling required APIs (first time can take a minute)…"
gcloud services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com

echo ">> deploying (builds the container from source)…"
gcloud run deploy "$SERVICE" \
  --source . \
  --region "$REGION" \
  --allow-unauthenticated \
  --min-instances 0 --max-instances 3 \
  --memory 1Gi --cpu 1 --port 8080 \
  --timeout 600

echo ">> DONE. Your public URL is printed above (the *.run.app link)."
