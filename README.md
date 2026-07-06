# dots.ocr Online Demo Deployment

This repository containerizes and deploys the [dots.ocr](https://github.com/rednote-hilab/dots.ocr) online demo using a GPU-accelerated multi-service architecture.

## Architecture Overview

The system is deployed using Docker Compose to orchestrate the services:
1. **Nginx Frontend Reverse Proxy**: Serves as the single ingress point on the custom port configured in `.env`. Intercepts static asset queries and serves them directly from cache/submodule files to optimize speed.
2. **Gradio/Streamlit Frontend (`dots-ocr-demo`)**: Prepares the user interface for loading images and displaying parser visual outputs, layout detection, web screen parsing, structured graphics (SVG) generation, and scene text spotting.
3. **vLLM Inference Server (`vllm-server`)**: Accelerates the VLM (dots.ocr) using the vLLM engine for high-throughput text parsing and recognition.

Check [docs/architecture.md](docs/architecture.md) and [docs/design.md](docs/design.md) for deeper design notes.

## Screenshots

To view a side-by-side visual comparison of the interface in both Light Mode and Dark Mode, see [screenshots.md](screenshots.md).

## Directory Structure

*   [AGENTS.md](AGENTS.md) - Agent guidelines and command references.
*   [docker-compose.yml](docker-compose.yml) - Main multi-container orchestrator.
*   [Dockerfile](Dockerfile) - Multi-stage build instruction.
*   [nginx.conf](nginx.conf) - Ingress reverse proxy and static asset router.
*   [install.sh](install.sh) - Local setup script (uses `uv`).
*   [run.sh](run.sh) - Local runtime script (uses `uv`).
*   [screenshots.md](screenshots.md) - Showcase of the online demo's user interface in Light Mode vs. Dark Mode.

## Prerequisites

- **NVIDIA GPU** with CUDA support.
- [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) (to pass GPUs to Docker containers).
- [Docker](https://docs.docker.com/) and **Docker Compose v2**.
- Python 3.12+ and [uv](https://github.com/astral-sh/uv) (for running locally without Docker).

## Getting Started

### 1. Configure the Environment
Create or edit the `.env` file in the root directory:
```env
PORT=7872
```

### 2. Run via Docker Compose
Build and run the GPU-accelerated services:
```bash
docker compose up -d --build
```
This launches the vLLM model engine, UI server, and Nginx proxy. You can access the interface on the port configured in `.env` (e.g. `http://localhost:7872`).

### 3. Run Locally (Development)
To run the Gradio interface locally without Docker (requires connecting to a running pipeline/vLLM API):
```bash
# Set up dependencies
./install.sh

# Run the frontend app
./run.sh
```