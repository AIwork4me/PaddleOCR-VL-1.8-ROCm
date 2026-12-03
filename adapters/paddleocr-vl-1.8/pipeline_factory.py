"""Shared construction of the official PaddleOCRVL v1.8 pipeline from a config template."""
from __future__ import annotations

import os
import re
from pathlib import Path

import yaml

ADAPTER_DIR = Path(__file__).resolve().parent
CONFIG_DIR = ADAPTER_DIR / "configs"

DEFAULT_KNOBS = {"VLM_DTYPE": "bfloat16", "VLM_ATTN": "sdpa", "LAYOUT_DEVICE": "cpu", "VLM_BATCH": -1}


def render_config(template: str, models_root: str, knobs: dict | None = None) -> dict:
    text = (CONFIG_DIR / template).read_text(encoding="utf-8")
    text = text.replace("<MODELS_ROOT>", Path(models_root).as_posix())
    for k, v in {**DEFAULT_KNOBS, **(knobs or {})}.items():
        text = text.replace(f"<{k}>", str(v))
    leftover = re.findall(r"<[A-Z_]+>", text)
    if leftover:
        raise ValueError(f"unrendered placeholders: {leftover}")
    return yaml.safe_load(text)


def build_pipeline(template: str, models_root: str, knobs: dict | None = None, device: str = "cpu"):
    # Offline and local-only: refuse hoster lookups, verified dirs only.
    os.environ["PADDLE_PDX_MODEL_SOURCE"] = "local"
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    cfg = render_config(template, models_root, knobs)
    os.environ["PADDLEX_DOC_POSTPROCESS_MODELS"] = cfg.get("doc_postprocess_models_dir") or ""
    from paddleocr import PaddleOCRVL

    return PaddleOCRVL(pipeline_version="v1.8", paddlex_config=cfg, device=device), cfg
