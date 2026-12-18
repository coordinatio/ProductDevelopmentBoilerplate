"""Общие утилиты скриптов .tools: метаданные проекта, запись файлов, вывод.

- `project_name()` / `load_config()` / `is_initialized()` — чтение
  `.tools/config.json` без дублирования логики (visualize.py, generator.py,
  update.py, init.py);
- `write_if_changed()` — запись генерируемых файлов без «плавающих» timestamp
  (generate_indexes.py, hypotheses_rollup.py);
- `ensure_utf8_stdout()` — UTF-8 вывод независимо от кодовой страницы консоли
  (вызывается всеми скриптами, печатающими эмодзи).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent / "config.json"
DEFAULT_PROJECT_NAME = "Product"

# Строка `timestamp: "..."` в YAML frontmatter генерируемых файлов.
_TIMESTAMP_LINE_RE = re.compile(r'^timestamp:[^\n]*\n?', re.MULTILINE)


def ensure_utf8_stdout() -> None:
    """Печатать вывод в UTF-8 независимо от кодовой страницы консоли.

    В Windows-консоли по умолчанию cp1251, и печать эмодзи (✅, 📬) падает с
    UnicodeEncodeError — из-за этого прерывался конвейер update.py.
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError):
            pass


def _strip_timestamp(text: str) -> str:
    """Убирает строку timestamp из frontmatter для сравнения содержимого."""
    return _TIMESTAMP_LINE_RE.sub("", text, count=1)


def write_if_changed(path: Path | str, content: str, *, ignore_timestamp: bool = True) -> bool:
    """Записать content в path, только если содержимое реально изменилось.

    При ignore_timestamp=True (по умолчанию) различие, ограниченное строкой
    `timestamp:` в frontmatter, изменением НЕ считается: существующий файл
    остаётся нетронутым (со старым timestamp), и повторный прогон генератора
    без смысловых правок не создаёт «плавающих» дат в git.

    Возвращает True, если файл был (пере)записан.

    Для файлов без строки `timestamp:` (например, index-файлы) функция
    вырождается в обычное побайтовое сравнение.
    """
    p = Path(path)
    if p.exists():
        old = p.read_text(encoding="utf-8")
        if ignore_timestamp:
            same = _strip_timestamp(old) == _strip_timestamp(content)
        else:
            same = old == content
        if same:
            return False
    p.write_text(content, encoding="utf-8")
    return True


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        return {}
    try:
        return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {}


def project_name() -> str:
    cfg = load_config()
    name = (cfg.get("project_name") or "").strip()
    if not name or name.startswith("<<"):
        return DEFAULT_PROJECT_NAME
    return name


def is_initialized() -> bool:
    marker = CONFIG_PATH.parent / ".initialized"
    return marker.exists()
