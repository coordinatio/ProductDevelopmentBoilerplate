#!/usr/bin/env python3
"""Генератор интерактивной визуализации знаний продуктового проекта.

Читает все .md файлы с YAML frontmatter, извлекает связи (markdown-линки,
H#, SEG-XX, TNN) и генерирует HTML с графом Cytoscape.js.

Имя проекта передаётся параметром `name=...` в `generate()` (см. visualize.py,
которая берёт его из .tools/config.json).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import sys
from html import escape
from urllib.parse import unquote
from markdown_it import MarkdownIt

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from content import PLACEHOLDER_TS, directories, markdown_files, read_document

MARKDOWN = MarkdownIt("commonmark", {"html": False}).enable("table")
LINK_RE = re.compile(r"\]\(([^)\s]+\.md)(?:#[A-Za-z0-9_\-]*)?\)")
H_RE = re.compile(r"\b(H\d{1,3})\b")
SEG_RE = re.compile(r"\b(SEG-\d{2})\b")
T_RE = re.compile(r"\b(T\d{1,3}[ab]?)\b")

TYPE_PALETTE = {
    "Segment": "#8b5cf6",
    "Hypothesis": "#3b82f6",
    "InterviewGuide": "#06b6d4",
    "InterviewAnalysis": "#10b981",
    "TechTask": "#f59e0b",
    "Backlog": "#f97316",
    "Research": "#ef4444",
    "ProjectDoc": "#6b7280",
    "HypothesisIndex": "#6366f1",
    "ProductDoc": "#ec4899",
    "GtmDoc": "#14b8a6",
    "RoadmapDoc": "#a855f7",
}
DEFAULT_NODE_COLOR = "#94a3b8"


@dataclass
class Concept:
    id: str
    type: str
    title: str
    description: str
    tags: list[str]
    body: str
    links_to: list[str] = field(default_factory=list)

    def to_node(self) -> dict[str, Any]:
        color = TYPE_PALETTE.get(self.type, DEFAULT_NODE_COLOR)
        return {
            "data": {
                "id": self.id,
                "label": self.title or self.id,
                "type": self.type,
                "description": self.description,
                "tags": self.tags,
                "color": color,
                "size": 30 + min(60, len(self.body) // 200),
            }
        }


def documents(root: Path):
    for directory in directories(root):
        for path in markdown_files(directory):
            if path.name.lower() not in {"index.md", "readme.md"} and not path.name.startswith("_"):
                yield path


def is_filled(fm: dict) -> bool:
    ts = str(fm.get("timestamp") or "").strip()
    return bool(ts) and ts != PLACEHOLDER_TS


def build_id_map(bundle_root: Path) -> dict[str, str]:
    mapping = {}
    for md_path in documents(bundle_root):
        rel = md_path.relative_to(bundle_root)
        rel = rel.with_suffix("")
        concept_id = "/".join(rel.parts)
        name = md_path.stem

        m = re.match(r"^(H\d{1,3})_", name)
        if m and md_path.parent.name == "catalog":
            mapping[m.group(1)] = concept_id

        m = re.match(r"^(SEG-\d{2})_", name)
        if m and md_path.parent.name == "segments":
            mapping[m.group(1)] = concept_id

        m = re.match(r"^(T\d{1,3}[ab]?)_", name)
        if m and md_path.parent.name == "tasks":
            mapping[m.group(1)] = concept_id

    return mapping


def extract_links(body: str, doc_dir: Path, bundle_root: Path, id_map: dict[str, str]) -> list[str]:
    out = []
    seen = set()
    bundle_root_resolved = bundle_root.resolve()

    for m in LINK_RE.finditer(body):
        target = unquote(m.group(1))
        if "://" in target or target.startswith("/"):
            continue
        try:
            resolved = (doc_dir / target).resolve().relative_to(bundle_root_resolved)
        except ValueError:
            continue
        rel = resolved.as_posix()
        if rel.endswith(".md"):
            rel = rel[:-3]
        if rel and rel not in seen:
            seen.add(rel)
            out.append(rel)

    for ref_re in (H_RE, SEG_RE, T_RE):
        for m in ref_re.finditer(body):
            ref = m.group(1)
            if ref in id_map:
                target = id_map[ref]
                if target not in seen:
                    seen.add(target)
                    out.append(target)

    return out


def walk_concepts(bundle_root: Path) -> list[Concept]:
    id_map = build_id_map(bundle_root)
    concepts = []

    for md_path in documents(bundle_root):
        rel_path = md_path.relative_to(bundle_root)

        rel = rel_path.with_suffix("")
        concept_id = "/".join(rel.parts)

        fm, body = read_document(md_path)

        if not fm:
            continue
        if not is_filled(fm):
            continue

        tags = fm.get("tags") or []
        if not isinstance(tags, list):
            tags = [str(tags)]

        concept = Concept(
            id=concept_id,
            type=str(fm.get("type") or "Unknown"),
            title=str(fm.get("title") or concept_id),
            description=str(fm.get("description") or ""),
            tags=[str(t) for t in tags],
            body=body or "",
            links_to=extract_links(body or "", md_path.parent, bundle_root, id_map),
        )
        concepts.append(concept)
    return concepts


def build_graph(concepts: list[Concept]) -> dict[str, Any]:
    ids = {c.id for c in concepts}
    nodes = [c.to_node() for c in concepts]
    edges = []
    seen_edges = set()

    for c in concepts:
        for target in c.links_to:
            if target == c.id or target not in ids:
                continue
            key = (c.id, target)
            if key in seen_edges:
                continue
            seen_edges.add(key)
            edges.append({
                "data": {
                    "id": f"{c.id}__{target}",
                    "source": c.id,
                    "target": target,
                }
            })

    bodies = {c.id: MARKDOWN.render(c.body) for c in concepts}
    types = sorted({c.type for c in concepts})
    return {
        "nodes": nodes,
        "edges": edges,
        "bodies": bodies,
        "types": types,
        "palette": TYPE_PALETTE,
    }


def generate(bundle_root: Path, out_path: Path, *, name: str | None = None) -> dict[str, int]:
    bundle_root = Path(bundle_root)
    out_path = Path(out_path)

    concepts = walk_concepts(bundle_root)
    graph = build_graph(concepts)

    viewer_dir = Path(__file__).parent
    template_path = viewer_dir / "templates" / "viz.html"
    template = template_path.read_text(encoding="utf-8")
    css_path = viewer_dir / "static" / "viz.css"
    css = css_path.read_text(encoding="utf-8")
    js_path = viewer_dir / "static" / "viz.js"
    js = js_path.read_text(encoding="utf-8")

    display_name = name or "Product"

    def inline_json(value):
        return json.dumps(value, ensure_ascii=False).replace("<", r"\u003c")

    html = (
        template
        .replace("/*__VIZ_CSS__*/", css)
        .replace("/*__VIZ_JS__*/", js)
        .replace("__BUNDLE_TITLE__", escape(display_name))
        .replace("__BUNDLE_NAME__", inline_json(display_name))
        .replace("__BUNDLE_DATA__", inline_json(graph))
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")

    return {"concepts": len(concepts), "edges": len(graph["edges"]), "bytes": len(html.encode("utf-8"))}


if __name__ == "__main__":
    import sys
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[2]
    out = root / "07_artifacts" / "viz.html"
    stats = generate(root, out)
    print(f"Сгенерировано: {stats['concepts']} концептов, {stats['edges']} связей, {stats['bytes']:,} байт")
    print(f"Файл: {out.relative_to(root)}")
