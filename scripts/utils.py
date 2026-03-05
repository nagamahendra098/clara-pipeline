"""
utils.py — Shared utilities for the Clara pipeline.
"""

import json
import os
import re
import hashlib
from datetime import datetime, timezone
from pathlib import Path


# ──────────────────────────────────────────────
# Account ID helpers
# ──────────────────────────────────────────────

def derive_account_id(filename: str) -> str:
    """
    Derive a stable account ID from a filename.
    Strips suffixes like _demo / _onboarding and normalises to uppercase.
    Falls back to a short hash when no ID pattern is found.
    """
    stem = Path(filename).stem  # e.g. "ACC-001_demo"
    # Try explicit ACC-XXX pattern first
    match = re.search(r"(ACC[-_]\d+)", stem, re.IGNORECASE)
    if match:
        return match.group(1).upper().replace("_", "-")
    # Otherwise hash the stem for repeatability
    short = hashlib.md5(stem.encode()).hexdigest()[:6].upper()
    return f"ACC-{short}"


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ──────────────────────────────────────────────
# File I/O
# ──────────────────────────────────────────────

def load_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


def save_json(data: dict, path: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"  ✓ Saved: {path}")


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def ensure_dir(path: str) -> None:
    Path(path).mkdir(parents=True, exist_ok=True)


# ──────────────────────────────────────────────
# Output path helpers
# ──────────────────────────────────────────────

def v1_dir(output_root: str, account_id: str) -> str:
    return os.path.join(output_root, account_id, "v1")


def v2_dir(output_root: str, account_id: str) -> str:
    return os.path.join(output_root, account_id, "v2")


# ──────────────────────────────────────────────
# JSON extraction from LLM responses
# ──────────────────────────────────────────────

def extract_json_from_text(text: str) -> dict:
    """
    Robustly extract the first JSON object from an LLM response.
    Handles markdown fences and stray text.
    """
    # Strip markdown fences
    text = re.sub(r"```(?:json)?", "", text).strip()
    # Find first { ... } block
    start = text.find("{")
    end = text.rfind("}") + 1
    if start == -1 or end == 0:
        raise ValueError("No JSON object found in LLM response")
    return json.loads(text[start:end])
