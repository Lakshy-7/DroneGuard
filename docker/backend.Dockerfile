FROM python:3.11-slim
ARG INSTALL_AI=false
WORKDIR /srv/backend
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgl1 && rm -rf /var/lib/apt/lists/*
COPY backend/requirements*.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
 && if [ "$INSTALL_AI" = "true" ]; then pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements-ai.txt; fi
COPY backend/ /srv/backend/
COPY scripts/ /srv/scripts/
RUN useradd --create-home app && mkdir -p /srv/data && chown -R app /srv/data /srv/backend/models_weights
USER app
EXPOSE 8000
CMD ["sh", "-c", "python /srv/backend/migrate.py && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
