# Build context is the repository root so the shared proto/ folder is available.
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1

COPY device/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt grpcio-tools==1.86.1

# Generate gRPC code from the shared contract (generated files are never committed).
COPY proto ./proto
RUN python -m grpc_tools.protoc -I proto --python_out=. --grpc_python_out=. proto/device.proto

COPY device/app ./app

EXPOSE 8080
CMD ["python", "-m", "app.main"]
