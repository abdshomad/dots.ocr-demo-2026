# Issue: ModuleNotFoundError: No module named 'dots_ocr.model'

## Symptoms
The `dots-ocr-demo` container crashed immediately on startup with the following traceback:
```
dots-ocr-demo  |   File "/app/dots.ocr/demo/demo_gradio.py", line 23, in <module>
dots-ocr-demo  |     from dots_ocr.utils import dict_promptmode_to_prompt
dots-ocr-demo  |   File "/opt/venv/lib/python3.12/site-packages/dots_ocr/__init__.py", line 1, in <module>
dots-ocr-demo  |     from .parser import DotsOCRParser
dots-ocr-demo  |   File "/opt/venv/lib/python3.12/site-packages/dots_ocr/parser.py", line 8, in <module>
dots-ocr-demo  |     from dots_ocr.model.inference import inference_with_vllm
dots-ocr-demo  | ModuleNotFoundError: No module named 'dots_ocr.model'
```

## Root Cause
The `dots_ocr/model` directory lacks an `__init__.py` file. Setuptools' `find_packages()` in `dots.ocr/setup.py` only indexes directories containing `__init__.py`. As a result, the `dots_ocr.model` package was excluded from the built Python wheel and could not be resolved when installed inside the container's virtual environment.

## Solution
Since modifying the read-only submodule files is prohibited under the submodule path policy, `/app/dots.ocr` was appended to the `PYTHONPATH` environment variable in the Dockerfile:
```dockerfile
ENV PYTHONPATH="/app/dots.ocr:${PYTHONPATH}"
```
This forces Python to look up modules directly from the source directory, successfully resolving the namespace package.
