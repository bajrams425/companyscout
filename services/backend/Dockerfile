FROM python:3.12.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.lock ./
RUN apt-get update && apt-get install -y --no-install-recommends libexpat1 osmium-tool && rm -rf /var/lib/apt/lists/* \
    && pip install --no-cache-dir -r requirements.lock && useradd --create-home --uid 10001 scout && mkdir -p /data && chown scout /data
COPY --chown=scout:scout . .
USER scout
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
