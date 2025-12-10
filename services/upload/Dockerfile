FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY services/upload/requirements.txt /app/services/upload/requirements.txt
RUN pip install --no-cache-dir -r services/upload/requirements.txt

COPY shared/ /app/shared/
COPY services/upload/ /app/services/upload/

EXPOSE 8002

CMD ["uvicorn", "services.upload.app.main:app", "--host", "0.0.0.0", "--port", "8002"]
