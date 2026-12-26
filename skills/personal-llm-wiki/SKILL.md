---
name: personal-llm-wiki
description: Operate the local Personal OKF / LLM Wiki Knowledge Distillation & Review Engine (`personal-llm-wiki`). Use whenever the user asks to distill personal notes/articles/experiences into their OKF 0.2 Markdown Wiki, search personal concepts/patterns/ADRs via SQLite FTS5, generate a weekly engineering review and 300-character reflection, find unwritten blog topic ideas and outlines in practical-tech-writing style, generate a Pre-PR domain pitfalls checklist, run Wiki health lint checks, or open the interactive local Wiki Web Workbench (`http://127.0.0.1:8790`).
---

# Personal OKF / LLM Wiki Skill

## Scope & Project Location

- Engine workspace: `<workspace>/personal-llm-wiki` (default local checkout: `~/.gemini/antigravity/scratch/personal-llm-wiki`)
- First-class compiled artifacts: `vault/` (OKF 0.2 Markdown files: `concepts/`, `patterns/`, `decisions/`, `reviews/`, `drafts/`, `checklists/`, `INDEX.md`, `LOG.md`)
- Search & graph index: `data/wiki.db` (SQLite FTS5) and `data/graph.json`

## Privacy & Read-Only Redlines (Mandatory)

1. **Never modify external source repositories** during ingestion (`aster`, experience directories, or git repos are read-only inputs).
2. **Never read `.env`, key files, credentials, or proprietary source code** into the Wiki.
3. **Always run `python3 wiki_cli.py lint` after distilling or manually editing `vault/`** and confirm `Sanitization Leaks: 0` and `Broken Wikilinks: 0`.
4. Keep personal machine paths in gitignored `config.local.json`; never commit credentials or intranet endpoints to git.

## Standard Workflows

### 1. Full Incremental Distillation (Weekly or After New Notes)

```bash
cd ~/.gemini/antigravity/scratch/personal-llm-wiki
python3 wiki_cli.py distill --days 7
```

Runs `ingest` (content-hash incremental) -> `compile` -> `review` -> `blog-ideas` -> `pitfalls` -> `lint`.

### 2. Add a Quick Reading Note or Engineering Reflection

Save a Markdown file with optional YAML frontmatter (`title`, `date`, `tags`, `domain`, `type`) into `inbox/`, then re-distill:

```bash
python3 wiki_cli.py ingest && python3 wiki_cli.py compile && python3 wiki_cli.py lint
```

### 3. Fast Bilingual FTS5 Lookup Before Designing or Writing

```bash
python3 wiki_cli.py search "前后台分离"
python3 wiki_cli.py search "OKF" --type concept
python3 wiki_cli.py search "死锁 ES"
```

### 4. Generate High-Compounding Outputs On Demand

```bash
# Weekly review + ~300-char reflection -> vault/reviews/weekly-YYYY-MM-DD.md
python3 wiki_cli.py review --days 7

# Unwritten blog topic pool + 3 practical-tech-writing outlines -> vault/drafts/
python3 wiki_cli.py blog-ideas

# Pre-PR anti-pattern checklist -> vault/checklists/
python3 wiki_cli.py pitfalls
python3 wiki_cli.py pitfalls --domain ai-agent
python3 wiki_cli.py pitfalls --domain backend-distributed
```

### 5. Optional LLM-Enhanced Distillation Mode

Offline `local` mode is the default and requires zero API keys. To enable OpenAI-compatible LLM enhancement via Python stdlib `urllib`:

```bash
export WIKI_LLM_BASE_URL="https://api.openai.com/v1"
export WIKI_LLM_API_KEY="sk-..."
export WIKI_LLM_MODEL="gpt-4o-mini"
python3 wiki_cli.py distill --mode llm
```

All outbound prompts and inbound responses are automatically passed through `Sanitizer`.

### 6. Launch Interactive Web Workbench

```bash
python3 wiki_cli.py serve --port 8790
# Open http://127.0.0.1:8790
```

## Installing Globally in Antigravity (User Confirmation Recommended)

Once approved by the user, symlink or copy `skills/personal-llm-wiki` into `~/.gemini/config/skills/personal-llm-wiki`:

```bash
ln -sfn ~/.gemini/antigravity/scratch/personal-llm-wiki/skills/personal-llm-wiki ~/.gemini/config/skills/personal-llm-wiki
```
