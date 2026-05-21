# AgentForge — Multi-Agent Code Intelligence Platform
# Multi-stage build keeps the runtime image small.

FROM python:3.11-slim AS builder
WORKDIR /build
COPY requirements.txt pyproject.toml ./
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

FROM python:3.11-slim
LABEL org.opencontainers.image.title="AgentForge" \
      org.opencontainers.image.description="Multi-Agent Code Intelligence Platform powered by Xiaomi MiMo" \
      org.opencontainers.image.source="https://github.com/stitnappp/mimo-agentforge" \
      org.opencontainers.image.licenses="MIT"

# Non-root user
RUN groupadd -r forge && useradd -r -g forge -d /app -s /sbin/nologin forge
WORKDIR /app

COPY --from=builder /install /usr/local
COPY . /app
RUN chown -R forge:forge /app

USER forge
ENV PYTHONPATH=/app \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    AGENTFORGE_HOME=/app

EXPOSE 8765

# Default: launch dashboard. Override CMD for orchestrator/watcher/MCP server.
CMD ["python", "-m", "src.dashboard.app"]
