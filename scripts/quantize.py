"""Quantize the f16 GGUF from the notebook to Q4_0, the format the CLI loads.

usage: uv run --extra run python scripts/quantize.py nib-f16.gguf ~/.cache/nib/nib-q4_0.gguf
"""
import ctypes
import sys

import llama_cpp

params = llama_cpp.llama_model_quantize_default_params()
params.ftype = llama_cpp.LLAMA_FTYPE_MOSTLY_Q4_0
sys.exit(llama_cpp.llama_model_quantize(sys.argv[1].encode(), sys.argv[2].encode(), ctypes.byref(params)))
