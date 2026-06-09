FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt gevent

COPY . .

EXPOSE 4001

CMD ["gunicorn", "--bind", "0.0.0.0:4001", "--timeout", "300", "--worker-class", "gevent", "--workers", "2", "app:app"]
