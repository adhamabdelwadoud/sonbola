# Hugging Face Space (Docker, free CPU): builds the Sanbula backend from the public GitHub repo.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
# changes whenever main gets a new commit -> a rebuild always pulls the latest code
ADD https://api.github.com/repos/adhamabdelwadoud/sonbola/git/refs/heads/main /tmp/version.json
RUN git clone --depth 1 https://github.com/adhamabdelwadoud/sonbola.git /app
WORKDIR /app
RUN pip install --no-cache-dir -r requirements.txt
RUN useradd -m -u 1000 user && mkdir -p /tmp/data && chown -R user /tmp/data /app
USER user
WORKDIR /app/backend
# non-secret settings; DATABASE_URL, GEMINI_API_KEY, ADMIN_PASSWORD, CORS_ORIGINS are Space secrets/variables
ENV DATA_DIR=/tmp/data APP_ENV=production PYTHONUNBUFFERED=1 ADMIN_USER=admin \
    LLM_PROVIDER=gemini GEMINI_MODEL=gemini-3.5-flash-lite CURRENCY=SAR
EXPOSE 7860
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port 7860 --proxy-headers --forwarded-allow-ips='*'"]
