---
type: ProjectDoc
title: "Журнал работы (chronological log)"
description: "Append-only журнал: ingest / query / lint / decision / init — что и когда происходило в проекте"
tags: []
timestamp: "YYYY-MM-DDTHH:MM:SS"
---

# Журнал работы (chronological log)

> Append-only лог в духе [karpathy llm-wiki](https://gist.github.com/karpathy/442a6bf555914893e9891c11519de94f) — фиксирует **операции** агента над репо (что обработали, что спросили, что причесали). Это **не лог решений** (это `03_decisions-log.md`) и **не план** (это `01_plan.md`).
>
> **Формат:** `## [YYYY-MM-DD] <тип> | <короткое описание>` + 1–3 строки тела.
>
> **Типы операций:**
> - `init` — инициализация проекта.
> - `ingest` — добавлен новый источник (статья, транскрипт, отчёт); агент его обработал, разнёс по wiki.
> - `query` — пользователь задал вопрос; ответ оформлен как wiki-страница.
> - `lint` — health-check репо (противоречия, орфаны, устаревшие сигналы).
> - `decision` — принято решение (дублируется в `03_decisions-log.md`).
>
> **Парсинг последних записей:** `grep "^## \[" 00_project/04_log.md | tail -5`.

---

<!-- INIT-FIRST-LOG-ENTRY -->
