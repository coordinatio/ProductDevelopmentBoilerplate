#!/usr/bin/env python3
"""Кросс-платформенная замена setup.sh для interview-transcription.

Создаёт виртуальное окружение через uv sync.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent
VENV_DIR = SKILL_DIR / ".venv"


def main() -> int:
    if not shutil.which("uv"):
        print("ERROR: 'uv' is required but not found.")
        print("Install: https://docs.astral.sh/uv/getting-started/installation/")
        return 1

    print("Creating Python environment (CPU-only PyTorch, ~2 GB)...")
    result = subprocess.run(["uv", "sync", "--locked"], cwd=str(SKILL_DIR))
    if result.returncode != 0:
        print(f"ERROR: uv sync failed with code {result.returncode}")
        return result.returncode

    print()
    print(f"Done. Environment ready at {VENV_DIR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
