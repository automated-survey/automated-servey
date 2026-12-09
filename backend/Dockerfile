FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml ./
COPY app ./app
RUN pip install --no-cache-dir -e .
# Chromium for the browser assistant. Set --build-arg INSTALL_BROWSER=false to skip (~400 MB).
ARG INSTALL_BROWSER=true
RUN if [ "$INSTALL_BROWSER" = "true" ]; then python -m playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/*; fi
COPY alembic.ini ./
COPY migrations ./migrations
# Local test site for the browser assistant: python -m testsite.server
COPY testsite ./testsite
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host ${BACKEND_HOST:-0.0.0.0} --port ${BACKEND_PORT:-8000}"]
