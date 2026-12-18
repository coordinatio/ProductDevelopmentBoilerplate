#!/usr/bin/env python3
"""Обёртка для генерации визуализации карты знаний проекта.

Вызывает generator.py из viewer/ и записывает результат в 07_artifacts/viz.html.
Имя проекта читается из .tools/config.json (см. _config.py).
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from _config import project_name  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent / "viewer"))
from generator import generate  # noqa: E402

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT = PROJECT_ROOT / "07_artifacts" / "viz.html"


def main():
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    name = project_name()
    stats = generate(PROJECT_ROOT, OUTPUT, name=name)
    print(f"Граф — узлов {stats['concepts']}, связей {stats['edges']}")
    print(f"Файл: {OUTPUT.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
