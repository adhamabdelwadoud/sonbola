FROM python:3.12-slim
WORKDIR /app
ARG WITH_VECTOR=0
COPY requirements.txt requirements-vector.txt ./
RUN pip install --no-cache-dir -r requirements.txt && if [ "$WITH_VECTOR" = "1" ]; then pip install --no-cache-dir -r requirements-vector.txt; fi
COPY backend/ backend/
COPY config/ config/
WORKDIR /app/backend
ENV DATA_DIR=/data APP_ENV=production PYTHONUNBUFFERED=1
RUN useradd -m app && mkdir -p /data && chown app /data
USER app
EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
