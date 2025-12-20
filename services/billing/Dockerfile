FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY services/billing/requirements.txt /app/services/billing/requirements.txt
RUN pip install --no-cache-dir -r services/billing/requirements.txt

COPY shared/ /app/shared/
COPY services/billing/ /app/services/billing/

EXPOSE 8005

CMD ["uvicorn", "services.billing.app.main:app", "--host", "0.0.0.0", "--port", "8005"]
