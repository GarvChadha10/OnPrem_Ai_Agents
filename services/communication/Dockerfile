FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY ./services/communication/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY ./services ./services

EXPOSE 8001
CMD ["uvicorn", "services.communication.main:app", "--host", "0.0.0.0", "--port", "8001"]
