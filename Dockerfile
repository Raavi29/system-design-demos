# The weir gateway.
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gunicorn>=21.2
COPY weir/ ./weir/
COPY weir.config.json .
EXPOSE 8080
# gunicorn is the real WSGI server; the app is built from WEIR_CONFIG.
CMD ["gunicorn", "--bind", "0.0.0.0:8080", "--workers", "2", "weir.wsgi:app"]
