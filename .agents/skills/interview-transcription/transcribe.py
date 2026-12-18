#!/usr/bin/env python3
"""Кросс-платформенная замена transcribe.sh для interview-transcription.

WhisperX hiq-preset wrapper.
Usage: python transcribe.py INPUT -o DIR [-s N] [-p TEXT]
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent
VENV_DIR = SKILL_DIR / ".venv"


def get_whisperx_path() -> Path:
    if sys.platform == "win32":
        return VENV_DIR / "Scripts" / "whisperx.exe"
    return VENV_DIR / "bin" / "whisperx"


def get_hf_token() -> str | None:
    token = os.environ.get("HF_TOKEN")
    if token:
        return token
    token = os.environ.get("HUGGING_FACE_HUB_TOKEN")
    if token:
        print("HF_TOKEN set from HUGGING_FACE_HUB_TOKEN")
        return token
    cache_path = Path.home() / ".cache" / "huggingface" / "token"
    if cache_path.is_file():
        print("HF_TOKEN loaded from ~/.cache/huggingface/token")
        return cache_path.read_text(encoding="utf-8").strip()
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description="WhisperX transcription wrapper")
    parser.add_argument("input", help="Input audio file")
    parser.add_argument("-o", "--output-dir", required=True, help="Output directory")
    parser.add_argument("-s", "--speakers", type=int, help="Known number of speakers")
    parser.add_argument("-p", "--prompt", help="Initial prompt with domain terminology")
    args = parser.parse_args()

    whisperx = get_whisperx_path()
    if not whisperx.is_file():
        print(f"ERROR: whisperx not found at {whisperx}")
        print(f"Run setup first: python {SKILL_DIR / 'setup.py'}")
        return 1

    hf_token = get_hf_token()
    if not hf_token:
        print("ERROR: no Hugging Face token found.")
        print("Required for pyannote diarization models.")
        return 1

    input_path = Path(args.input).resolve()
    if not input_path.is_file():
        print(f"ERROR: file not found: {input_path}")
        return 1

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    cmd = [
        str(whisperx),
        str(input_path),
        "--model", "large-v3",
        "--language", "ru",
        "--align_model", "jonatasgrosman/wav2vec2-xls-r-1b-russian",
        "--device", "cpu",
        "--compute_type", "float32",
        "--batch_size", "4",
        "--vad_method", "pyannote",
        "--diarize",
        "--output_dir", str(output_dir),
        "--output_format", "txt",
        "--print_progress", "True",
    ]

    if args.speakers:
        cmd.extend(["--min_speakers", str(args.speakers), "--max_speakers", str(args.speakers)])

    if args.prompt:
        cmd.extend(["--initial_prompt", args.prompt])

    env = os.environ.copy()
    env["HF_TOKEN"] = hf_token

    print("Transcription started (CPU, may take a long time)...")

    result = subprocess.run(cmd, env=env)
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
