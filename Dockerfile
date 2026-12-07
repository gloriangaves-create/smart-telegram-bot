FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY bot/ ./bot/
COPY main.py .

RUN mkdir -p /app/data && useradd -m appuser && chown -R appuser:appuser /app
USER appuser

VOLUME ["/app/data"]

CMD ["python", "main.py"]
