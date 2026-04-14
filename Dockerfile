# ─────────────────────────────────────────────────────────────────
# Scalable Service API — Multi-stage Dockerfile
# ─────────────────────────────────────────────────────────────────
#
# Stage 1 (builder): installs all dependencies into a venv
# Stage 2 (runtime): copies only the venv + app code — no build tools
#
# Multi-stage builds keep the final image small and secure.
# Build tools (gcc, pip) are not present in the runtime image.
#
# Build:   docker build -t scalable-service .
# Run:     docker compose up
# ─────────────────────────────────────────────────────────────────

# ── Stage 1: Builder ─────────────────────────────────────────────
FROM python:3.11-slim AS builder

WORKDIR /build

# Install build dependencies (needed for psycopg2, Pillow)
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Create isolated virtualenv
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Install Python dependencies — copy requirements first for Docker layer caching.
# If only code changes (not requirements), this layer is reused → faster builds.
COPY requirements.txt .
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# ── Stage 2: Runtime ─────────────────────────────────────────────
FROM python:3.11-slim AS runtime

# Runtime system deps only (no gcc)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq5 \
    && rm -rf /var/lib/apt/lists/*

# Non-root user for security — never run app as root in production
RUN groupadd --gid 1001 appgroup && \
    useradd --uid 1001 --gid appgroup --no-create-home appuser

WORKDIR /app

# Copy virtualenv from builder (not the full build stage)
COPY --from=builder /opt/venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy application code
COPY --chown=appuser:appgroup . .

# Create directories the app needs at runtime
RUN mkdir -p /app/staticfiles /app/media && \
    chown -R appuser:appgroup /app/staticfiles /app/media

# Switch to non-root user
USER appuser

# Collect static files at build time (not runtime)
RUN python manage.py collectstatic --noinput --settings=scalable_service.settings 2>/dev/null || true

# Expose application port
EXPOSE 8000

# Health check — Docker will restart the container if this fails 3x
HEALTHCHECK --interval=30s --timeout=10s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/health/')" || exit 1

# Production entrypoint: gunicorn with 4 sync workers
# Workers = (2 × CPU cores) + 1 is the standard formula for sync WSGI
CMD ["gunicorn", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "4", \
     "--timeout", "60", \
     "--access-logfile", "-", \
     "--error-logfile", "-", \
     "--log-level", "info", \
     "scalable_service.wsgi:application"]
