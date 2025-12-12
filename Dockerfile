# ============================================
# Yarom - CPU Dockerfile
# Lightweight image for CPU-only inference
# ============================================

# Stage 1: Builder
FROM python:3.11-slim as builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Create virtual environment
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ============================================
# Stage 2: Runtime
FROM python:3.11-slim as runtime

# Labels
LABEL maintainer="bhumi46"
LABEL description="Yarom - AI-Powered Productivity Agent (CPU)"
LABEL version="1.0.0"

# Environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PATH="/opt/venv/bin:$PATH" \
    # App-specific
    LLM_BACKEND=openai \
    FORCE_CPU=true \
    TIMEZONE=UTC

WORKDIR /app

# Install runtime dependencies only
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/* \
    && apt-get clean

# Copy virtual environment from builder
COPY --from=builder /opt/venv /opt/venv

# Copy application code
COPY src/ ./src/
COPY main.py .
COPY .env.example .

# Create non-root user for security
RUN useradd --create-home --shell /bin/bash yarom && \
    chown -R yarom:yarom /app

USER yarom

# Create directories for credentials and cache
RUN mkdir -p /app/.cache

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "from src.config import AGENT_NAME; print(AGENT_NAME)" || exit 1

# Default command
ENTRYPOINT ["python", "main.py"]
CMD ["--help"]
