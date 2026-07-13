# Cloud Run / local container for the AI Financial Wellness Coach
FROM python:3.12-slim

WORKDIR /app

# system deps kept minimal; add build-essential only if a wheel needs compiling
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# generate the demo datasets at build time so the container is self-contained
RUN python src/data_generator.py && python src/data_multicustomer.py

# Cloud Run injects $PORT (default 8080). Streamlit must bind to it on 0.0.0.0.
ENV PORT=8080
EXPOSE 8080

CMD ["sh", "-c", "streamlit run app.py --server.port=${PORT} --server.address=0.0.0.0 --server.headless=true --server.enableCORS=false --runner.magicEnabled=false"]
