FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --timeout 500 --no-cache-dir -r requirements.txt

COPY . .

ENV PYTHONUNBUFFERED=1

CMD ["python", "worker.py"]