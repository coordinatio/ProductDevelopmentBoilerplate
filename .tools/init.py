#!/usr/bin/env python3
"""Однократная инициализация частной копии шаблона продуктовой вики."""

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.dont_write_bytecode = True
try:
    from content import PLACEHOLDER_TS, directories, markdown_files, parse_frontmatter
    import markdown_it  # noqa: F401  # проверяем до изменений
except ImportError:
    sys.exit("Установите зависимости: python -m pip install -r .tools/requirements.txt")

from _config import CONFIG_PATH, ensure_utf8_stdout, is_initialized, load_config

ROOT = Path(__file__).resolve().parent.parent
MARKER = ROOT / ".tools/.initialized"
FIELDS = {
    "product_name": "Название продукта",
    "product_oneliner": "Идея продукта в одном-двух предложениях",
    "company": "Компания",
    "base_product": "Базовый продукт",
    "mvp_horizon": "Горизонт MVP",
    "geography": "География",
}
REQUIRED = {"product_name", "product_oneliner"}
TOKEN = re.compile(r"<<([A-Z_]+)>>")


def arguments():
    parser = argparse.ArgumentParser(description=__doc__)
    for key, prompt in FIELDS.items():
        parser.add_argument("--" + key.replace("_", "-"), help=prompt)
    parser.add_argument("--dry-run", action="store_true", help="Показать план без записи")
    parser.add_argument("--no-update", action="store_true", help="Отложить пересборку")
    args = parser.parse_args()
    if is_initialized() or load_config().get("initialized_at"):
        parser.error("Вики уже создана. Для пересборки выполните python .tools/update.py.")
    interactive = sys.stdin.isatty() and all(getattr(args, key) is None for key in FIELDS)
    values = {}
    for key, label in FIELDS.items():
        if interactive:
            value = input(label + ("" if key in REQUIRED else " (можно пропустить)") + ": ")
        else:
            value = getattr(args, key) or ""
        value = value.strip()
        if not value and key in REQUIRED:
            parser.error(f"Заполните поле «{label}» (--{key.replace('_', '-')}).")
        if "\n" in value or "\r" in value or TOKEN.search(value):
            parser.error(f"Поле «{label}» должно занимать одну строку без маркеров шаблона.")
        values[key] = value
    return args, values


def render(text, values):
    def replace(match):
        return values.get(match[1].lower()) or match[0]

    if text.startswith("---\n"):
        # В заголовках шаблонов маркеры находятся внутри двойных кавычек YAML.
        head, sep, body = text.partition("\n---\n")
        head = TOKEN.sub(lambda m: json.dumps(replace(m), ensure_ascii=False)[1:-1], head)
        result = head + sep + TOKEN.sub(replace, body)
        parse_frontmatter(result)
        return result
    return TOKEN.sub(replace, text)


def main():
    ensure_utf8_stdout()
    args, values = arguments()
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    day = now[:10]
    name = values["product_name"].replace("|", r"\|")
    changes = {}
    for directory in directories(ROOT):
        for path in markdown_files(directory):
            rel = path.relative_to(ROOT).as_posix()
            if rel in {"README.md", "index.md"}:
                continue
            old = path.read_text(encoding="utf-8")
            new = render(old, values)
            if rel == "AGENTS.md":
                new = re.sub(
                    r"<!-- INIT-STOP-BLOCK-START -->.*?<!-- INIT-STOP-BLOCK-END -->",
                    f"> Вики создана {day}. Метаданные проекта — в `.tools/config.json`.",
                    new, flags=re.S,
                )
            elif rel == "00_project/01_plan.md":
                new = new.replace("Инициализация ⬜", "Инициализация 🟡", 1)
                new = new.replace("- [ ] Запущен `python", "- [x] Запущен `python", 1)
                new = new.replace("- [ ] Поставлен маркер", "- [x] Поставлен маркер", 1)
                new = new.replace(PLACEHOLDER_TS, now, 1)
            elif rel == "00_project/03_decisions-log.md":
                new = new.replace("<!-- INIT-FIRST-DECISION-ROW -->",
                                  f"| 1 | {day} | meta | Название проекта — {name}. | Инициализация |")
                new = new.replace(PLACEHOLDER_TS, now, 1)
            elif rel == "00_project/04_log.md":
                new = new.replace("<!-- INIT-FIRST-LOG-ENTRY -->",
                                  f"## [{day}] init | Вики создана\n\nЗаписаны [решение об имени]"
                                  "(03_decisions-log.md) и [план проекта](01_plan.md).")
                new = new.replace(PLACEHOLDER_TS, now, 1)
            if new != old:
                changes[path] = new
    config = dict(values, initialized_at=now)
    config["project_name"] = config.pop("product_name")
    changes[CONFIG_PATH] = json.dumps(config, ensure_ascii=False, indent=2) + "\n"
    changes[MARKER] = now + "\n"
    print("Изменятся файлы:" if args.dry_run else "Создаём вики:")
    for path in changes:
        print(" ", path.relative_to(ROOT))
    if args.dry_run:
        return 0
    for path, data in changes.items():
        path.write_text(data, encoding="utf-8")
    if not args.no_update:
        result = subprocess.run([sys.executable, str(ROOT / ".tools/update.py")])
        if result.returncode:
            print("Вики создана. После исправления ошибки повторите python .tools/update.py.")
            return result.returncode
    print("Заполните разделы 1 и 2 в AGENTS.md.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
