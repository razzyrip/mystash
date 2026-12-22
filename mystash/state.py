"""Shared service state (rebuild, snapshot) in JSON files – the hub and web run as separate processes."""
from __future__ import annotations

import json
import os
from pathlib import Path


def write_state(state_dir: Path, name: str, data: dict) -> None:
    state_dir.mkdir(parents=True, exist_ok=True)
    tmp = state_dir / f".{name}.json.tmp"
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, state_dir / f"{name}.json")


def read_state(state_dir: Path, name: str) -> dict:
    try:
        return json.loads((state_dir / f"{name}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
