FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY services/notification/requirements.txt /app/services/notification/requirements.txt
RUN pip install --no-cache-dir -r services/notification/requirements.txt

COPY shared/ /app/shared/
COPY services/notification/ /app/services/notification/

EXPOSE 8004

CMD ["uvicorn", "services.notification.app.main:app", "--host", "0.0.0.0", "--port", "8004"]
