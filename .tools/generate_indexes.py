#!/usr/bin/env python3
"""Генерирует index.md в каждой папке продуктового проекта.

Читает YAML frontmatter из всех .md файлов и создаёт навигационные
индексы для быстрого обзора содержимого папок (агентами и людьми).

Шаблоны (`_TEMPLATE*.md`) пропускаются — они не часть контента.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from content import directories, markdown_files, read_document
from _config import write_if_changed

PROJECT_ROOT = Path(__file__).resolve().parent.parent
INDEX_NAME = "index.md"

TYPE_LABELS = {
    "Segment": "Сегменты",
    "Hypothesis": "Гипотезы",
    "HypothesisIndex": "Каталог гипотез",
    "InterviewGuide": "Гайды интервью",
    "InterviewAnalysis": "Анализы интервью",
    "TechTask": "Технические задачи",
    "Backlog": "Бэклог",
    "Research": "Исследования",
    "ProjectDoc": "Проектные документы",
    "ProductDoc": "Образ продукта",
    "GtmDoc": "GTM",
    "RoadmapDoc": "Дорожная карта",
}


def collect_entries(directory: Path) -> list[tuple[str, dict, str]]:
    entries = []
    for md_file in markdown_files(directory):
        if md_file.name == INDEX_NAME:
            continue
        if md_file.name.startswith("_"):
            continue
        fm, _ = read_document(md_file)
        if not fm:
            continue
        entries.append((md_file.name, fm, md_file.stem))
    return entries


def collect_subdirs(directory: Path) -> list[tuple[str, int]]:
    counts = defaultdict(int)
    for folder in directories(directory):
        if folder == directory:
            continue
        counts[folder.relative_to(directory).parts[0]] += sum(
            file.name != INDEX_NAME for file in markdown_files(folder)
        )
    return [(name, count) for name, count in counts.items() if count]


def generate_index(directory: Path) -> str:
    entries = collect_entries(directory)
    subdirs = collect_subdirs(directory)

    lines = ["# Содержимое", ""]

    if subdirs:
        lines.append("## Папки")
        lines.append("")
        for name, count in subdirs:
            lines.append(f"* [{name}](./{name}/) ({count} Markdown)")
        lines.append("")

    if entries:
        grouped = defaultdict(list)
        for filename, fm, stem in entries:
            doc_type = fm.get("type", "Other")
            grouped[doc_type].append((filename, fm, stem))

        for doc_type in sorted(grouped.keys()):
            label = TYPE_LABELS.get(doc_type, doc_type)
            lines.append(f"## {label}")
            lines.append("")
            for filename, fm, stem in sorted(grouped[doc_type], key=lambda x: x[0]):
                title = fm.get("title", stem)
                desc = str(fm.get("description") or "")
                if desc:
                    desc_clean = desc[:120]
                    if len(desc) > 120:
                        desc_clean = desc_clean.rsplit(" ", 1)[0] + "…"
                    desc_clean = desc_clean.rstrip(".,;")
                else:
                    desc_clean = ""
                entry = f"* [{title}](./{filename})"
                if desc_clean and desc_clean != title:
                    entry += f" — {desc_clean}"
                lines.append(entry)
            lines.append("")

    return "\n".join(lines)


def main():
    generated = 0

    for directory in directories(PROJECT_ROOT):
        index_path = directory / INDEX_NAME
        if index_path.is_symlink():
            continue
        if directory != PROJECT_ROOT and not index_path.exists() and not collect_entries(directory):
            continue
        index_content = generate_index(directory)
        write_if_changed(index_path, index_content)
        generated += 1
        rel = directory.relative_to(PROJECT_ROOT)
        print(f"  {rel / INDEX_NAME}")

    print(f"\nСгенерировано {generated} index-файлов")


if __name__ == "__main__":
    main()
