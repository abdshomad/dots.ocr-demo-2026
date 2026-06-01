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

EXPOSE 7872

# Launch the Gradio app with global builtin injections and dynamic parser patches for custom_prompt and temperature
CMD ["sh", "-c", "socat TCP-LISTEN:8000,fork TCP:dotsocr-vllm-server:8000 & python -c \"import builtins; from dots_ocr.parser import DotsOCRParser; from dots_ocr.utils import dict_promptmode_to_prompt; builtins.DotsMOCRParser = DotsOCRParser; orig_parse = DotsOCRParser.parse_image; \ndef patched_parse(self, input_path, filename, prompt_mode, save_dir, bbox=None, fitz_preprocess=False, custom_prompt=None, temperature=None):\n    old_temp = self.temperature\n    old_prompt = dict_promptmode_to_prompt.get(prompt_mode)\n    if temperature is not None: self.temperature = temperature\n    if custom_prompt: dict_promptmode_to_prompt[prompt_mode] = custom_prompt\n    try: return orig_parse(self, input_path, filename, prompt_mode, save_dir, bbox=bbox, fitz_preprocess=fitz_preprocess)\n    finally:\n        self.temperature = old_temp\n        if old_prompt is not None: dict_promptmode_to_prompt[prompt_mode] = old_prompt\nDotsOCRParser.parse_image = patched_parse; import sys; sys.path.insert(0, '/app/dots.ocr'); from demo.demo_gradio import create_gradio_interface; create_gradio_interface().queue().launch(server_name='0.0.0.0', server_port=7872)\""]
