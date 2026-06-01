# ==========================================
# Stage 1: Build Stage (Installs compilers & dependencies)
# ==========================================
FROM python:3.12-slim AS builder

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1

# Install build-time dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    git \
    curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Create a virtual environment for isolation
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Copy the submodule folder to install the packages and requirements
COPY dots.ocr /app/dots.ocr

# Upgrade pip and install the dots_ocr package along with its requirements
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir fastapi uvicorn jinja2 aiohttp python-multipart pillow && \
    pip install --no-cache-dir /app/dots.ocr

# ==========================================
# Stage 2: Final Runtime Stage (Minimal size)
# ==========================================
FROM python:3.12-slim AS dots-ocr-demo

ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1
ENV PATH="/opt/venv/bin:$PATH"
ENV PYTHONPATH="/app/dots.ocr:${PYTHONPATH}"

# Install only minimal runtime dependencies (OpenCV, CairoSVG, and Port Forwarding)
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libcairo2 \
    socat \
    && rm -rf /var/lib/apt/lists/*

# Set working directory to the submodule root so relative asset paths resolve correctly
WORKDIR /app/dots.ocr

# Copy the pre-built virtual environment from builder stage
COPY --from=builder /opt/venv /opt/venv

# Copy the submodule code and configuration files needed at runtime
COPY dots.ocr /app/dots.ocr
COPY .env /app/dots.ocr/.env
COPY nginx.conf /app/dots.ocr/nginx.conf
COPY dots_api.py /app/dots.ocr/dots_api.py

EXPOSE 7872

# Launch the FastAPI app with global builtin injections and dynamic parser patches
CMD ["sh", "-c", "socat TCP-LISTEN:8000,fork TCP:dotsocr-vllm-server:8000 & python /app/dots.ocr/dots_api.py"]

