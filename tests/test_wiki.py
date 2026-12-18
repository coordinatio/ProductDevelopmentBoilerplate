"""Проверки на чистой копии шаблона. Временные данные полностью вымышлены."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ProductWiki(unittest.TestCase):
    def setUp(self):
        if (ROOT / ".tools/.initialized").exists():
            self.skipTest("Проверка запуска требует чистой копии шаблона")
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "new wiki"
        # Берём только инструменты и минимальный набор шаблонов.
        for folder in (".tools", "00_project", "02_audience/hypotheses"):
            shutil.copytree(ROOT / folder, self.root / folder,
                            ignore=shutil.ignore_patterns("__pycache__", ".venv", "raw"))
        shutil.copy(ROOT / "AGENTS.md", self.root)
        self.analysis = self.root / "02_audience/interviews/analysis"
        self.analysis.mkdir(parents=True)
        self.catalog = self.root / "02_audience/hypotheses/04_hypotheses-catalog.md"
        self.tracker = self.catalog.with_name("05_hypotheses-status-tracker.md")
        self.viz = self.root / "07_artifacts/viz.html"
        self.init = ("init.py", "--product-name", 'Комната "А"',
                     "--product-oneliner", "Проверяем, какие переговорные пустуют.")

    def cli(self, tool, *args, fail=False):
        result = subprocess.run([sys.executable, "-B", ".tools/" + tool, *args],
                                cwd=self.root, capture_output=True, encoding="utf-8",
                                stdin=subprocess.DEVNULL)
        self.assertEqual(result.returncode != 0, fail, result.stdout + result.stderr)
        return result.stdout + result.stderr

    def graph(self):
        html = self.viz.read_text(encoding="utf-8")
        return json.loads(re.search(r"window\.BUNDLE = (.+);", html)[1])

    def test_start(self):
        cfg = self.root / ".tools/config.json"
        original = cfg.read_bytes()
        self.cli("init.py", fail=True)
        self.cli(*self.init, "--dry-run")
        self.assertEqual(cfg.read_bytes(), original)
        self.assertFalse((self.root / ".tools/.initialized").exists())
        self.cli(*self.init)
        self.assertEqual(json.loads(cfg.read_bytes())["project_name"], 'Комната "А"')
        self.assertNotIn("INIT-STOP", (self.root / "AGENTS.md").read_text(encoding="utf-8"))
        self.assertEqual(len(self.graph()["nodes"]), 3)
        self.assertEqual(len(self.graph()["edges"]), 2)
        self.cli(*self.init, fail=True)
        before = {p: p.read_bytes() for p in self.root.rglob("*.md")}
        self.cli("update.py")
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*.md")})

    def test_excluded_sources(self):
        for folder in ("raw", ".local", "02_audience/interviews/transcripts"):
            path = self.root / folder
            path.mkdir(parents=True)
            text = '---\ntype: Research\ntitle: local-source\ntimestamp: 2026-01-01\n---\n<<PRODUCT_NAME>>'
            for i in range(2):
                (path / f"{i}.md").write_text(text, encoding="utf-8")
        self.cli(*self.init)
        self.assertNotIn("local-source", self.viz.read_text(encoding="utf-8"))
        for path in self.root.rglob("0.md"):
            self.assertEqual(text, path.read_text(encoding="utf-8"))
            self.assertFalse(path.with_name("index.md").exists())

    def add_hypotheses(self):
        text = self.catalog.read_text(encoding="utf-8")
        assert "| H? | <формулировка>" in text
        text = re.sub(r"^\| H\? \| <формулировка>.*",
                      "| H1 | Бронь снимают | SEG-01 | поведение |\n"
                      "| H2 | Отменять удобно | SEG-01 | восприятие |", text, flags=re.M)
        self.catalog.write_text(text, encoding="utf-8")

    def interview(self, code, sign="✅", cls="ПОВЕД"):
        text = f"""---
type: InterviewAnalysis
timestamp: "2026-01-01T12:00:00"
---
## §6. Статус гипотез

| ID | Сигнал | Класс | Уверенность | Цитата | Против |
|---|---|---|---|---|---|
| H1 — Бронь снимают | {sign} | `[{cls}]` | В | [L4] | — |
| H2 — Отменять удобно | ✅ | [МНЕН] | С | [L2] | — |

## §12. Выводы

| ID | Сигнал | Класс |
|---|---|---|
| H1 | ❌ | [ПОВЕД] |
"""
        path = self.analysis / f"{code}_interview.md"
        path.write_text(text, encoding="utf-8")
        return path

    def test_independent_segments_and_rebuild(self):
        self.add_hypotheses()
        self.interview("SEG-01_01")
        self.interview("SEG-02_01")
        self.cli("update.py")
        report = self.tracker.read_text(encoding="utf-8")
        self.assertEqual(report.count("| 🔹 |"), 4)
        self.interview("SEG-01_02", cls="МНЕН")
        self.cli("update.py")
        report = self.tracker.read_text(encoding="utf-8")
        self.assertIn("| восприятие | SEG-01 | ✅ |", report)
        self.assertIn("| поведение | SEG-01 | 🔹 |", report)
        self.interview("SEG-01_02")
        self.cli("update.py")
        self.assertIn("| поведение | SEG-01 | ✅ |", self.tracker.read_text(encoding="utf-8"))
        self.interview("SEG-01_03", "❌")
        self.cli("update.py")
        report = self.tracker.read_text(encoding="utf-8")
        self.assertIn("| поведение | SEG-01 | ⚠️ |", report)
        self.assertIn("| поведение | SEG-02 | 🔹 |", report)
        self.assertEqual(len(self.graph()["edges"]), 4)

    def test_duplicate_or_unknown_id(self):
        self.add_hypotheses()
        file = self.interview("SEG-01_01")
        self.cli("update.py")
        before = self.tracker.read_bytes()
        duplicate = file.with_name("SEG-01_01_copy.md")
        shutil.copy(file, duplicate)
        self.assertIn("уже есть разбор", self.cli("update.py", fail=True))
        duplicate.unlink()
        file.write_text(file.read_text(encoding="utf-8").replace("H1", "H3"), encoding="utf-8")
        self.assertIn("отсутствует", self.cli("update.py", fail=True))
        self.assertEqual(before, self.tracker.read_bytes())
