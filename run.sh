#!/bin/bash
# Load environment variables from .env file if it exists
if [ -f .env ]; then
  export $(grep -v '^#' .env | xargs)
fi

# Fallback to default port 7876 if PORT is not set
PORT_TO_RUN=${PORT:-7876}

echo "Starting Gradio application on port $PORT_TO_RUN..."
uv run python dots.ocr/demo/demo_gradio.py "$PORT_TO_RUN"
