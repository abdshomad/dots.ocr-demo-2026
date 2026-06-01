# Issue: NameError: name 'DotsMOCRParser' is not defined

## Symptoms
After resolving the import issue, the Gradio container crashed with:
```
dots-ocr-demo  |   File "/app/dots.ocr/demo/demo_gradio.py", line 145, in <module>
dots-ocr-demo  |     def get_parser(model_name: str, min_pixels: int = None, max_pixels: int = None) -> DotsMOCRParser:
dots-ocr-demo  |                         ^^^^^^^^^^^^^^
dots-ocr-demo  | NameError: name 'DotsMOCRParser' is not defined. Did you mean: 'DotsOCRParser'?
```

## Root Cause
The upstream codebase imported `DotsOCRParser` on line 29, but on line 145 used a misspelled class name (`DotsMOCRParser`) as a function return type annotation. Because Python evaluates type annotations in function signatures at import time, this raised a runtime `NameError`.

## Solution
Instead of editing the submodule file, a python alias wrapper was added in the Dockerfile `CMD` instruction to inject `DotsMOCRParser` into the global `builtins` namespace before importing `demo_gradio.py`:
```bash
python -c "import builtins; from dots_ocr.parser import DotsOCRParser; builtins.DotsMOCRParser = DotsOCRParser; ... from demo.demo_gradio import create_gradio_interface; create_gradio_interface().queue().launch(...)"
```
This resolves the name dynamically at runtime.
