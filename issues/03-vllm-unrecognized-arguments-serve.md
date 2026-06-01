# Issue: api_server.py: error: unrecognized arguments: serve

## Symptoms
The `dotsocr-vllm-server` container failed to start and logged the following error:
```
dotsocr-vllm-server  | api_server.py: error: unrecognized arguments: serve rednote-hilab/dots.mocr
```

## Root Cause
The official `vllm/vllm-openai:v0.11.0` base image defines a default entrypoint executing `python3 -m vllm.entrypoints.openai.api_server`. The command `vllm serve rednote-hilab/dots.mocr` was appended to this entrypoint, resulting in invalid arguments being passed to `api_server.py`.

## Solution
Cleared the entrypoint in the `docker-compose.yml` (`entrypoint: []`), allowing `vllm serve` to run as the main command process without conflicts:
```yaml
entrypoint: []
command: >
  vllm serve rednote-hilab/dots.mocr
  --tensor-parallel-size 1
  --gpu-memory-utilization 0.9
  --chat-template-content-format string
  --served-model-name model
  --trust-remote-code
```
