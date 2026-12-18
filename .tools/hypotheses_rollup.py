"""Сверяет §6 разборов с каталогом и собирает сводку по сегментам."""

import argparse
import re
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from markdown_it import MarkdownIt

from _config import ensure_utf8_stdout, write_if_changed
from content import PLACEHOLDER_TS, markdown_files

ROOT = Path(__file__).resolve().parents[1] / "02_audience"
ANALYSIS = ROOT / "interviews/analysis"
CATALOG = ROOT / "hypotheses/04_hypotheses-catalog.md"
TRACKER = ROOT / "hypotheses/05_hypotheses-status-tracker.md"
PARSER = MarkdownIt("commonmark").enable("table")
THRESHOLD = 2


def rows(path):
    """Таблицы Markdown с указанием раздела и номера строки. Код пропускаем."""
    tokens = PARSER.parse(path.read_text(encoding="utf-8"))
    heading = ""
    for i, token in enumerate(tokens):
        if token.type == "heading_open" and token.tag in {"h1", "h2"}:
            heading = tokens[i + 1].content.strip()
        elif token.type == "tr_open":
            line = token.map[0] + 1
            cells = []
        elif token.type == "td_open":
            cells.append(tokens[i + 1].content.strip())
        elif token.type == "tr_close" and cells:
            yield heading, cells, f"{path.name}:{line}"


def catalog():
    result = {}
    for heading, cells, location in rows(CATALOG):
        if not heading.startswith("Группа "):
            continue
        hid = cells[0]
        if hid in {"H?", "H??", "…"}:
            continue
        if not re.fullmatch(r"H\d+", hid):
            raise ValueError(f"{location} — нужен ID вида H1")
        if hid in result:
            raise ValueError(f"{location} — повтор ID {hid}")
        if len(cells) != 4 or cells[3] not in {"поведение", "восприятие"}:
            raise ValueError(f"{location} — укажите тип «поведение» или «восприятие»")
        result[hid] = cells[1], cells[3]
    return result


def analyses(items):
    registry = defaultdict(list)
    codes = set()
    for path in markdown_files(ANALYSIS):
        if not path.name.startswith("SEG-"):
            continue
        match = re.fullmatch(r"(SEG-\d{2})_(\d{2,})(?:_.+)?", path.stem)
        if not match:
            raise ValueError(f"{path.name} — ожидается имя SEG-XX_NN или SEG-XX_NN_slug")
        segment, number = match.groups()
        code = f"{segment}_{number}"
        if code in codes:
            raise ValueError(f"{path.name} — уже есть разбор {code}")
        codes.add(code)
        seen = set()
        for heading, cells, location in rows(path):
            if not re.match(r"^§6\b", heading):
                continue
            hid = cells[0].split(" ", 1)[0]
            if hid not in items or "[ОТМЕНЕНА]" in items[hid][0]:
                raise ValueError(f"{location} — {hid} отсутствует в активном каталоге")
            if hid in seen:
                raise ValueError(f"{location} — {hid} дважды встречается в §6")
            seen.add(hid)
            if len(cells) != 6:
                raise ValueError(f"{location} — в §6 должно быть шесть столбцов")
            sign, kind = (x.strip("`").replace("\ufe0f", "") for x in cells[1:3])
            if sign in {"НД", "—", "⬜"}:
                continue
            if sign not in {"✅", "❌", "⚠"} or kind not in {"[ПОВЕД]", "[МНЕН]", "[ВЫВОД]"}:
                raise ValueError(f"{location} — проверьте знак и класс свидетельства")
            if not re.search(r"\[L\d+", cells[4]):
                raise ValueError(f"{location} — дайте ссылку на строку расшифровки [L…]")
            registry[hid, segment].append((sign, kind, code, path.name))
        if not seen:
            raise ValueError(f"{path.name} — нет строк с гипотезами в разделе «## §6.»")
    return registry


def status(kind, evidence):
    signs = [sign for sign, cls, *_ in evidence
             if cls == "[ПОВЕД]" or (cls == "[МНЕН]" and kind == "восприятие")]
    plus, minus = signs.count("✅"), signs.count("❌")
    if plus and minus:
        return "⚠️"
    if plus >= THRESHOLD:
        return "✅"
    if minus >= THRESHOLD:
        return "❌"
    if plus or minus:
        return "🔹"
    return "⚠️" if "⚠" in signs else "⬜"


def render(items, registry):
    timestamp = datetime.now().astimezone().isoformat(timespec="seconds") if items else PLACEHOLDER_TS
    lines = [f'''---
type: HypothesisIndex
title: "Сводка по гипотезам"
description: "Статусы по сегментам и ссылки на разборы интервью"
tags: []
timestamp: "{timestamp}"
---

# Сводка по гипотезам

Файл собирается командой `python .tools/update.py`. Исправляйте [каталог](04_hypotheses-catalog.md) и §6 [разборов интервью](../interviews/analysis/). При следующей сборке изменения в этом файле будут потеряны.

- Внутри одного сегмента нужны как минимум {THRESHOLD} разных интервью с одинаковым знаком и ни одного с обратным. ✅ означает подтверждение, ❌ — опровержение. Это рабочий порог для обсуждения с командой.
- Для поведения учитываются `[ПОВЕД]`, для восприятия также `[МНЕН]`. Интерпретации `[ВЫВОД]` видны в источниках, но на статус не влияют.
- 🔹 — наблюдений меньше порога. ⚠️ — есть противоположные свидетельства или только смешанные сигналы. Смешанный сигнал не прибавляет голосов ни одной стороне. ⬜ — подходящих свидетельств нет.

| ID | Гипотеза | Тип | Сегмент | Статус | Источники |
|---|---|---|---|---|---|''']
    for hid, (title, kind) in items.items():
        if "[ОТМЕНЕНА]" in title:
            continue
        title = title.replace("|", r"\|")
        segments = sorted(seg for key, seg in registry if key == hid)
        for segment in segments or ["—"]:
            evidence = registry.get((hid, segment), [])
            refs = ", ".join(
                f"[{code}](../interviews/analysis/{quote(filename)}) {sign} `{cls}`"
                for sign, cls, code, filename in evidence
            )
            lines.append(f"| {hid} | {title} | {kind} | {segment} | {status(kind, evidence)} | {refs or '—'} |")
    return "\n".join(lines) + "\n"


def main():
    ensure_utf8_stdout()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Обновить файл сводки")
    args = parser.parse_args()
    try:
        items = catalog()
        output = render(items, analyses(items))
    except ValueError as error:
        sys.exit(str(error))
    if args.write:
        changed = write_if_changed(TRACKER, output)
        print(f"{TRACKER.name} — {'обновлено' if changed else 'без изменений'}")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
