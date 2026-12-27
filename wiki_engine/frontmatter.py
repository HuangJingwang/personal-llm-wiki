"""OKF 0.2 Frontmatter, Human-Machine Partition Protocol, and Atomic File I/O.

Ensures user hand-edited Markdown cards and `<!-- WIKI:HUMAN:START --> ... <!-- WIKI:HUMAN:END -->`
sections are NEVER destroyed during compilation or regeneration, and every vault file write
uses `.tmp` + `os.fsync()` + `os.replace()` atomicity.
"""

from __future__ import annotations

import os
import re
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


AUTO_START = "<!-- WIKI:AUTO:START -->"
AUTO_END = "<!-- WIKI:AUTO:END -->"
HUMAN_START = "<!-- WIKI:HUMAN:START -->"
HUMAN_END = "<!-- WIKI:HUMAN:END -->"

HUMAN_PLACEHOLDER = (
    "<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->"
)

FRONTMATTER_RE = re.compile(r"^---\s*\n([\s\S]*?)\n---\s*\n?", re.MULTILINE)
WIKILINK_RE = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")

AUTO_BLOCK_RE = re.compile(
    re.escape(AUTO_START) + r"\s*\n?([\s\S]*?)\n?\s*" + re.escape(AUTO_END)
)
HUMAN_BLOCK_RE = re.compile(
    re.escape(HUMAN_START) + r"\s*\n?([\s\S]*?)\n?\s*" + re.escape(HUMAN_END)
)


def yaml_quote(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ")
    return f'"{escaped}"'


def format_frontmatter(meta: Dict[str, Any]) -> str:
    """Serialize OKF 0.2 YAML frontmatter deterministically."""
    lines = ["---"]
    for key, val in meta.items():
        if isinstance(val, list):
            if not val:
                lines.append(f"{key}: []")
            elif all(isinstance(x, dict) for x in val):
                lines.append(f"{key}:")
                for item in val:
                    first = True
                    for ik, iv in item.items():
                        prefix = "  - " if first else "    "
                        first = False
                        lines.append(f"{prefix}{ik}: {yaml_quote(str(iv))}")
            else:
                formatted = ", ".join(yaml_quote(str(x)) for x in val)
                lines.append(f"{key}: [{formatted}]")
        elif isinstance(val, bool):
            lines.append(f"{key}: {'true' if val else 'false'}")
        elif isinstance(val, (int, float)):
            lines.append(f"{key}: {val}")
        else:
            lines.append(f"{key}: {yaml_quote(str(val))}")
    lines.append("---")
    return "\n".join(lines)


def _unquote(val: str) -> str:
    val = val.strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
        inner = val[1:-1]
        if val[0] == '"':
            inner = inner.replace('\\"', '"').replace("\\\\", "\\")
        return inner
    return val


def _parse_inline_list(raw: str) -> List[str]:
    inner = raw.strip()[1:-1].strip()
    if not inner:
        return []
    items: List[str] = []
    cur: List[str] = []
    in_quote: Optional[str] = None
    escaped = False
    for ch in inner:
        if escaped:
            cur.append(ch)
            escaped = False
            continue
        if ch == "\\" and in_quote == '"':
            cur.append(ch)
            escaped = True
            continue
        if ch in ('"', "'"):
            if in_quote is None:
                in_quote = ch
            elif in_quote == ch:
                in_quote = None
            cur.append(ch)
            continue
        if ch == "," and in_quote is None:
            token = _unquote("".join(cur).strip())
            if token:
                items.append(token)
            cur = []
            continue
        cur.append(ch)
    tail = _unquote("".join(cur).strip())
    if tail:
        items.append(tail)
    return items


def parse_frontmatter(markdown_text: str) -> Tuple[Dict[str, Any], str]:
    """Parse OKF 0.2 YAML frontmatter (scalars, booleans, ints, lists, dict lists)."""
    m = FRONTMATTER_RE.match(markdown_text or "")
    if not m:
        return {}, markdown_text or ""

    raw_yaml = m.group(1)
    body = (markdown_text or "")[m.end() :]
    meta: Dict[str, Any] = {}

    lines = raw_yaml.splitlines()
    i = 0
    while i < len(lines):
        raw_line = lines[i]
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if ":" not in raw_line or raw_line.startswith(" "):
            i += 1
            continue
        key, val = raw_line.split(":", 1)
        key = key.strip()
        val = val.strip()

        if not val:
            # Block list (either strings or list of dicts like provenance)
            block_items: List[Any] = []
            i += 1
            while i < len(lines):
                sub = lines[i]
                if not sub.strip():
                    i += 1
                    continue
                if not sub.startswith(" "):
                    break
                s_strip = sub.strip()
                if s_strip.startswith("- "):
                    rest = s_strip[2:].strip()
                    if ":" in rest:
                        item_dict: Dict[str, str] = {}
                        dk, dv = rest.split(":", 1)
                        item_dict[dk.strip()] = _unquote(dv)
                        i += 1
                        while i < len(lines):
                            cont = lines[i]
                            if not cont.strip():
                                i += 1
                                continue
                            if cont.startswith("    ") and not cont.strip().startswith("- ") and ":" in cont:
                                ck, cv = cont.strip().split(":", 1)
                                item_dict[ck.strip()] = _unquote(cv)
                                i += 1
                            else:
                                break
                        block_items.append(item_dict)
                        continue
                    else:
                        block_items.append(_unquote(rest))
                i += 1
            meta[key] = block_items
            continue

        if val.startswith("[") and val.endswith("]"):
            meta[key] = _parse_inline_list(val)
        elif val.lower() == "true":
            meta[key] = True
        elif val.lower() == "false":
            meta[key] = False
        elif re.fullmatch(r"-?\d+", val):
            meta[key] = int(val)
        elif re.fullmatch(r"-?\d+\.\d+", val):
            meta[key] = float(val)
        else:
            meta[key] = _unquote(val)
        i += 1

    return meta, body


def _is_meaningful_human_text(text: str) -> bool:
    stripped = (text or "").replace(HUMAN_PLACEHOLDER, "").strip()
    # Ignore empty HTML comments only
    without_comments = re.sub(r"<!--[\s\S]*?-->", "", stripped).strip()
    return bool(without_comments)


def extract_human_notes(existing_markdown: Optional[str]) -> str:
    """Extract preserved human content from an existing vault file.

    Preserves both:
    1. Content inside `<!-- WIKI:HUMAN:START --> ... <!-- WIKI:HUMAN:END -->`
    2. Any manual sections appended after `<!-- WIKI:AUTO:END -->` (outside markers)
    3. Legacy `## 个人补充` / `## 个人笔记` sections if present on pre-partition files
    """
    if not existing_markdown:
        return ""

    _, body = parse_frontmatter(existing_markdown)
    parts: List[str] = []

    hm = HUMAN_BLOCK_RE.search(body)
    if hm:
        inner = hm.group(1).strip()
        if _is_meaningful_human_text(inner):
            parts.append(inner)
        # Also preserve any text appended AFTER HUMAN_END
        after_human = body[hm.end() :].strip()
        if _is_meaningful_human_text(after_human):
            parts.append(after_human)
        # And any text accidentally inserted between AUTO_END and HUMAN_START
        am = AUTO_BLOCK_RE.search(body)
        if am and am.end() < hm.start():
            between = body[am.end() : hm.start()].strip()
            if _is_meaningful_human_text(between):
                parts.insert(0, between)
    else:
        am = AUTO_BLOCK_RE.search(body)
        if am:
            after_auto = body[am.end() :].strip()
            if _is_meaningful_human_text(after_auto):
                parts.append(after_auto)
        else:
            # Legacy pre-partition file: check for manual personal-notes heading at tail
            manual_match = re.search(
                r"(^##\s+(?:个人补充|个人笔记|人工批注|手工备注|My Notes|Personal Notes)[\s\S]*$)",
                body,
                re.MULTILINE | re.IGNORECASE,
            )
            if manual_match and _is_meaningful_human_text(manual_match.group(1)):
                parts.append(manual_match.group(1).strip())

    return "\n\n".join(parts).strip()


def inspect_existing_vault_file(path: Path) -> Optional[Dict[str, Any]]:
    """Inspect an existing markdown file on disk before compilation or cleanup."""
    if not path.exists() or not path.is_file():
        return None
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError:
        return None
    meta, body = parse_frontmatter(raw)
    managed_by = str(meta.get("managed_by") or "").strip().lower()
    locked = bool(meta.get("locked", False))
    human_notes = extract_human_notes(raw)

    # Determine if file is hand-authored / protected
    if not managed_by:
        if meta.get("okf_version"):
            managed_by = "hybrid" if human_notes else "auto"
        else:
            # Hand-created markdown file without OKF compiler marker -> treat as human!
            managed_by = "human"

    is_protected = locked or managed_by == "human"
    can_auto_prune = (managed_by == "auto") and (not locked) and (not human_notes)

    return {
        "path": path,
        "raw": raw,
        "meta": meta,
        "body": body,
        "managed_by": managed_by,
        "locked": locked,
        "human_notes": human_notes,
        "is_protected": is_protected,
        "can_auto_prune": can_auto_prune,
    }


def compose_partitioned_document(
    meta: Dict[str, Any],
    auto_body: str,
    existing_markdown: Optional[str] = None,
    human_override: Optional[str] = None,
) -> Tuple[str, str]:
    """Compose an OKF 0.2 document with AUTO + HUMAN partition markers.

    Returns `(full_markdown, effective_managed_by)`.
    """
    if human_override is not None:
        human_notes = human_override.strip() if _is_meaningful_human_text(human_override) else ""
    else:
        human_notes = extract_human_notes(existing_markdown)

    managed_by = "hybrid" if human_notes else "auto"
    final_meta = dict(meta)
    final_meta["managed_by"] = managed_by
    final_meta["locked"] = bool(final_meta.get("locked", False))

    fm_str = format_frontmatter(final_meta)
    human_inner = human_notes if human_notes else HUMAN_PLACEHOLDER

    doc = (
        f"{fm_str}\n\n"
        f"{AUTO_START}\n"
        f"{auto_body.strip()}\n"
        f"{AUTO_END}\n\n"
        f"{HUMAN_START}\n"
        f"{human_inner}\n"
        f"{HUMAN_END}\n"
    )
    return doc, managed_by


def update_human_notes_document(
    existing_markdown: str,
    new_notes: str,
) -> Tuple[str, str]:
    """Update only the HUMAN block (and managed_by frontmatter) of an existing document.

    Preserves the AUTO section byte-for-byte. Returns `(updated_markdown, managed_by)`.
    """
    meta, body = parse_frontmatter(existing_markdown)
    clean_notes = new_notes.strip() if _is_meaningful_human_text(new_notes) else ""
    prev_managed = str(meta.get("managed_by") or "auto").strip().lower()
    if prev_managed == "human":
        managed_by = "human"
    else:
        managed_by = "hybrid" if clean_notes else "auto"

    meta["managed_by"] = managed_by
    if "locked" not in meta:
        meta["locked"] = False

    human_inner = clean_notes if clean_notes else HUMAN_PLACEHOLDER
    human_section = f"{HUMAN_START}\n{human_inner}\n{HUMAN_END}"

    if HUMAN_BLOCK_RE.search(body):
        new_body = HUMAN_BLOCK_RE.sub(lambda _: human_section, body, count=1).strip()
    elif AUTO_BLOCK_RE.search(body):
        new_body = f"{body.strip()}\n\n{human_section}"
    else:
        if prev_managed == "human":
            new_body = f"{body.strip()}\n\n{human_section}" if body.strip() else human_section
        else:
            new_body = f"{AUTO_START}\n{body.strip()}\n{AUTO_END}\n\n{human_section}"

    fm_str = format_frontmatter(meta)
    return f"{fm_str}\n\n{new_body}\n", managed_by


def atomic_write_text(path: Path, content: str) -> None:
    """Atomically write UTF-8 text via sibling `.tmp` + `fsync` + `os.replace`."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with tmp_path.open("w", encoding="utf-8") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        raise


def build_page_record_from_disk(
    info: Dict[str, Any],
    vault_dir: Path,
    default_page_type: str,
    today: str,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """Index a human-managed or locked vault Markdown file into SQLite without modifying disk."""
    path: Path = info["path"]
    meta: Dict[str, Any] = info["meta"]
    raw: str = info["raw"]
    body: str = info["body"]
    rel_path = str(path.relative_to(vault_dir))
    slug = str(meta.get("slug") or path.stem).strip()
    page_type = str(meta.get("type") or default_page_type).strip().lower()
    if page_type not in ("concept", "pattern", "decision", "review", "draft", "checklist"):
        page_type = default_page_type
    page_id = str(meta.get("id") or f"{page_type}/{slug}").strip()

    heading_m = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
    title = str(meta.get("title") or (heading_m.group(1).strip() if heading_m else slug))
    desc = str(meta.get("description") or "").strip()
    if not desc:
        first_para = next(
            (
                ln.strip()
                for ln in body.splitlines()
                if ln.strip() and not ln.strip().startswith(("#", "<!--", ">", "|", "-"))
            ),
            "",
        )
        desc = first_para[:160]

    tags = meta.get("tags") if isinstance(meta.get("tags"), list) else []
    provenance = meta.get("provenance") if isinstance(meta.get("provenance"), list) else []
    if not provenance:
        provenance = [
            {
                "source_id": f"human:{rel_path}",
                "title": f"手工维护卡片：{title}",
                "date": str(meta.get("updated_at") or today)[:10],
                "kind": "human_authored",
            }
        ]

    # Extract outgoing [[wikilinks]]
    link_strings: List[str] = []
    out_links: List[Dict[str, Any]] = []
    seen_targets = set()
    for wm in WIKILINK_RE.finditer(raw):
        target = wm.group(1).strip()
        label = (wm.group(2) or "").strip()
        if not target or target == page_id:
            continue
        link_str = f"[[{target}|{label}]]" if label else f"[[{target}]]"
        if link_str not in link_strings:
            link_strings.append(link_str)
        if target not in seen_targets:
            seen_targets.add(target)
            out_links.append(
                {
                    "source_page_id": page_id,
                    "target_page_id": target,
                    "relation": "relates_to",
                    "weight": 2.0,
                }
            )

    sources_count = int(meta.get("sources_count") or len(provenance))
    updated_at = str(meta.get("source_latest_at") or meta.get("updated_at") or today)[:10]
    last_verified = str(meta.get("last_verified") or today)[:10]

    record = {
        "page_id": page_id,
        "page_type": page_type,
        "slug": slug,
        "title": title,
        "description": desc,
        "domain": str(meta.get("domain") or "general-engineering"),
        "tags": [str(t) for t in tags],
        "status": str(meta.get("status") or "active"),
        "confidence": str(meta.get("confidence") or "high"),
        "managed_by": info["managed_by"],
        "locked": bool(info["locked"]),
        "file_path": rel_path,
        "body_markdown": raw,
        "provenance": provenance,
        "links": link_strings,
        "sources_count": sources_count,
        "updated_at": updated_at,
        "last_verified": last_verified,
    }
    return record, out_links
