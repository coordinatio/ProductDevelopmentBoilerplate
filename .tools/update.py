#!/usr/bin/env python3
"""Кросс-платформенная замена update.sh.

Запускает hypotheses_rollup.py, generate_indexes.py и visualize.py.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent

sys.path.insert(0, str(SCRIPT_DIR))
from _config import ensure_utf8_stdout, project_name

ensure_utf8_stdout()


def run_step(label: str, script: str, *args: str) -> None:
    print(f"[{label}]", flush=True)
    # PYTHONIOENCODING — страховка для дочерних процессов: в Windows-консоли
    # с cp1251 печать эмодзи иначе роняет шаг конвейера.
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    result = subprocess.run(
        [sys.executable, str(SCRIPT_DIR / script), *args],
        cwd=str(SCRIPT_DIR.parent),
        env=env,
    )
    if result.returncode != 0:
        print(f"  Ошибка: {script} завершился с кодом {result.returncode}", flush=True)
        sys.exit(result.returncode)
    print(flush=True)


def main() -> None:
    name = project_name()
    print(f"Обновление артефактов проекта «{name}»...\n", flush=True)

    run_step("1/3 Сводка по гипотезам...", "hypotheses_rollup.py", "--write")
    run_step("2/3 Генерация индексов...", "generate_indexes.py")
    run_step("3/3 Генерация визуализации...", "visualize.py")

    print("Готово.")


if __name__ == "__main__":
    main()
