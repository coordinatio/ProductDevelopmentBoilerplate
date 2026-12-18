"""Общие границы поиска для инициализации, индексов и графа."""

import os
import re
from pathlib import Path

import yaml

PRIVATE_DIRS = {"raw", "transcripts", "node_modules", "venv", "__pycache__"}
PLACEHOLDER_TS = "YYYY-MM-DDTHH:MM:SS"


def directories(root: Path):
    for folder, dirs, _files in os.walk(root, followlinks=False):
        path = Path(folder)
        dirs[:] = sorted(
            d for d in dirs
            if not d.startswith(".") and d not in PRIVATE_DIRS and not (path / d).is_symlink()
        )
        yield path


def markdown_files(directory: Path):
    for path in sorted(directory.glob("*.md")):
        if not path.name.startswith(".") and path.is_file() and not path.is_symlink():
            yield path


def parse_frontmatter(text: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        return {}, text
    parts = re.split(r"^---[ \t]*$", text, maxsplit=2, flags=re.MULTILINE)
    if len(parts) != 3:
        return {}, text
    fields = yaml.safe_load(parts[1]) or {}
    if not isinstance(fields, dict):
        raise ValueError("В заголовке YAML ожидается набор полей.")
    return fields, parts[2]


def read_document(path: Path) -> tuple[dict, str]:
    try:
        return parse_frontmatter(path.read_text(encoding="utf-8"))
    except (yaml.YAMLError, ValueError) as exc:
        raise ValueError(f"Проверьте заголовок YAML в {path.name}") from exc
