FROM python:3.12-slim AS builder
WORKDIR /app
COPY backend/requirements.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.12-slim
WORKDIR /app
COPY --from=builder /install /usr/local
COPY backend/agent/      agent/
COPY backend/mcp_server/ mcp_server/
COPY backend/api/        api/
COPY frontend/           frontend/

ENV PORT=8080
EXPOSE 8080
CMD ["sh","-c","uvicorn api.app:app --host 0.0.0.0 --port $PORT"]