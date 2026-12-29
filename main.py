"""Sandbox entrypoint for predicted-options-all-week-01.

The grader runs: python3 -P -s /bot/main.py (Python 3.13, network-isolated).
This competition scores only /output/PREDICTED.json — the bind-by-receipt file
linking this entry to our predicted.gg agent "quiet-carry" — so the entrypoint
copies it from the bot folder to /output, byte for byte, and nothing else.

The live trading bot itself (bot/quiet_carry.py) runs on our own
infrastructure against https://api.predicted.gg; see bot/quiet_carry.py.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

SOURCE_CANDIDATES = (
    Path("/bot/PREDICTED.json"),
    Path(__file__).resolve().parent / "PREDICTED.json",
    Path(__file__).resolve().parent.parent / "PREDICTED.json",
)
OUTPUT = Path("/output/PREDICTED.json")
MAX_BYTES = 16384


def find_source() -> Path:
    for candidate in SOURCE_CANDIDATES:
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        "PREDICTED.json not found; expected it beside main.py or at /bot/PREDICTED.json"
    )


def main() -> int:
    src = find_source()
    raw = src.read_bytes()
    if len(raw) > MAX_BYTES:
        raise ValueError(f"PREDICTED.json is {len(raw)} bytes; cap is {MAX_BYTES}")
    json.loads(raw.decode("utf-8"))  # must be valid UTF-8 JSON
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, OUTPUT)
    print(f"copied {src} -> {OUTPUT} ({len(raw)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
