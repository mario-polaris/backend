FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY services/auth/requirements.txt /app/services/auth/requirements.txt
RUN pip install --no-cache-dir -r services/auth/requirements.txt

COPY shared/ /app/shared/
COPY services/auth/ /app/services/auth/

# Generate gRPC stubs from proto
RUN python -m grpc_tools.protoc \
    -I services/auth/proto \
    --python_out=services/auth/app/grpc_server \
    --grpc_python_out=services/auth/app/grpc_server \
    --pyi_out=services/auth/app/grpc_server \
    services/auth/proto/auth.proto

# Fix imports in generated grpc file (protoc generates absolute imports)
RUN sed -i 's/import auth_pb2/from services.auth.app.grpc_server import auth_pb2/' \
    services/auth/app/grpc_server/auth_pb2_grpc.py

EXPOSE 8001 50051

CMD ["uvicorn", "services.auth.app.main:app", "--host", "0.0.0.0", "--port", "8001"]
