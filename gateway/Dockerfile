FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY gateway/requirements.txt /app/gateway/requirements.txt
RUN pip install --no-cache-dir -r gateway/requirements.txt

COPY shared/ /app/shared/
COPY services/auth/proto/ /app/services/auth/proto/
COPY gateway/ /app/gateway/

# Generate gRPC stubs from auth proto (gateway needs to call auth service)
RUN python -m grpc_tools.protoc \
    -I services/auth/proto \
    --python_out=gateway/app \
    --grpc_python_out=gateway/app \
    --pyi_out=gateway/app \
    services/auth/proto/auth.proto

# Fix imports in generated grpc file
RUN sed -i 's/import auth_pb2/from gateway.app import auth_pb2/' \
    gateway/app/auth_pb2_grpc.py

EXPOSE 8000

CMD ["uvicorn", "gateway.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
