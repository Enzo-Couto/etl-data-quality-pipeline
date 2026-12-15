FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Run the services as an unprivileged user instead of root.
RUN useradd --system --uid 10001 --no-create-home app
COPY --chown=app:app api.py consumer.py ./
USER app

CMD ["uvicorn", "api:app", "--host", "0.0.0.0", "--port", "8000"]
