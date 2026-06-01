#!/bin/bash
# Initialize and sync project dependencies locally using uv
[ -f pyproject.toml ] || uv init
uv add -r dots.ocr/requirements.txt
uv sync
