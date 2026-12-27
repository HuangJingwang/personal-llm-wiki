/* Two-Phase Safe Markdown Renderer
 *
 * Phase 1: Protect fenced code blocks (with language tag + copy button) and inline `code`
 *          spans with sentinel placeholders so [[wikilinks]], *emphasis*, or [links]()
 *          inside code NEVER corrupt HTML.
 * Phase 2: Parse headings, horizontal rules, blockquotes, nested indented ul/ol lists,
 *          clean `.task-item` checkboxes (no double bullet), tables wrapped in `.table-wrap`,
 *          safe-protocol `[text](url)` links, `[[wikilink]]` chips, ~~strike~~, and emphasis.
 * Phase 3: Restore escaped inline code and fenced code blocks cleanly.
 */

import { escHtml } from "./api.js";

function sanitizeUrl(rawUrl) {
  const trimmed = String(rawUrl || "").trim();
  if (!trimmed) return null;
  if (trimmed.startsWith("#")) return trimmed;
  try {
    const parsed = new URL(trimmed, window.location.origin);
    if (parsed.protocol === "https:" || parsed.protocol === "http:" || parsed.protocol === "mailto:") {
      return trimmed;
    }
  } catch {
    return null;
  }
  return null;
}

export function highlightTermsHtml(rawText, terms = []) {
  let escaped = escHtml(rawText || "");
  if (!terms || !terms.length) return escaped;
  const cleaned = [...new Set(terms.map((t) => String(t || "").trim()).filter((t) => t.length >= 2))]
    .sort((a, b) => b.length - a.length)
    .slice(0, 8);
  if (!cleaned.length) return escaped;
  const pattern = cleaned.map((t) => escHtml(t).replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|");
  if (!pattern) return escaped;
  try {
    const re = new RegExp(`(${pattern})`, "gi");
    return escaped.replace(re, "<mark>$1</mark>");
  } catch {
    return escaped;
  }
}

export function renderInlineMarkdown(text) {
  const codeTokens = [];
  let protectedStr = String(text || "").replace(/`([^`]+)`/g, (_, inner) => {
    const idx = codeTokens.length;
    codeTokens.push(`<code>${escHtml(inner)}</code>`);
    return `@@INLINECODE_${idx}@@`;
  });

  // Escape raw HTML before inserting safe generated markup
  let s = escHtml(protectedStr);

  // [[page_id|Label]] or [[page_id]]
  s = s.replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, (_, target, label) => {
    const cleanTarget = target.trim();
    const display = (label || cleanTarget).trim();
    return `<a class="wikilink-chip" href="#wiki/page=${encodeURIComponent(cleanTarget)}" data-wikilink="${escHtml(cleanTarget)}">${display}</a>`;
  });

  // [text](url) with strict safe-protocol allowlist
  s = s.replace(/\[([^\]]+)\]\(([^)\s]+)\)/g, (_, label, url) => {
    const safe = sanitizeUrl(url);
    if (!safe) {
      return label;
    }
    const external = safe.startsWith("http://") || safe.startsWith("https://");
    const attrs = external ? ' target="_blank" rel="noopener noreferrer"' : "";
    return `<a href="${escHtml(safe)}"${attrs}>${label}</a>`;
  });

  // Strikethrough, bold & italic (safe because inline code is protected by sentinels)
  s = s.replace(/~~([^~]+)~~/g, "<del>$1</del>");
  s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  s = s.replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>");

  // Phase 3: Restore inline code sentinels
  s = s.replace(/@@INLINECODE_(\d+)@@/g, (_, i) => codeTokens[Number(i)] || "");
  return s;
}

function buildCodeBlockHtml(lang, content) {
  const safeLang = escHtml((lang || "text").trim() || "text");
  const safeCode = escHtml(content);
  return `<div class="code-block"><div class="code-block-head"><span class="code-lang">${safeLang}</span><button type="button" class="code-copy-btn">复制代码</button></div><pre><code>${safeCode}</code></pre></div>`;
}

export function wireCodeCopyButtons(rootEl, onCopied) {
  if (!rootEl) return;
  rootEl.querySelectorAll(".code-copy-btn").forEach((btn) => {
    if (btn.dataset.wired) return;
    btn.dataset.wired = "1";
    btn.addEventListener("click", async () => {
      const codeEl = btn.closest(".code-block")?.querySelector("pre code");
      if (!codeEl) return;
      try {
        await navigator.clipboard.writeText(codeEl.textContent || "");
        const prev = btn.textContent;
        btn.textContent = "已复制";
        if (onCopied) onCopied();
        setTimeout(() => {
          btn.textContent = prev;
        }, 1500);
      } catch {
        btn.textContent = "复制失败";
      }
    });
  });
}

export function renderMarkdown(md) {
  if (!md) return "";
  const normalized = String(md).replace(/\r\n/g, "\n");

  // Phase 1: Extract fenced code blocks (gracefully closes unclosed EOF blocks)
  const codeBlocks = [];
  const rawLines = normalized.split("\n");
  const lines = [];
  let inFence = false;
  let fenceLang = "";
  let fenceBuf = [];

  for (let i = 0; i < rawLines.length; i++) {
    const line = rawLines[i];
    const trimmedFence = line.trim();
    if (trimmedFence.startsWith("```")) {
      if (!inFence) {
        inFence = true;
        fenceLang = trimmedFence.slice(3).trim().split(/\s+/)[0] || "";
        fenceBuf = [];
      } else {
        const idx = codeBlocks.length;
        codeBlocks.push(buildCodeBlockHtml(fenceLang, fenceBuf.join("\n")));
        lines.push(`@@CODEBLOCK_${idx}@@`);
        inFence = false;
        fenceLang = "";
        fenceBuf = [];
      }
      continue;
    }
    if (inFence) {
      fenceBuf.push(line);
    } else {
      lines.push(line);
    }
  }
  if (inFence) {
    const idx = codeBlocks.length;
    codeBlocks.push(buildCodeBlockHtml(fenceLang, fenceBuf.join("\n")));
    lines.push(`@@CODEBLOCK_${idx}@@`);
  }

  // Phase 2: Block-level parsing with nested indented list stack
  const out = [];
  const listStack = []; // [{ tag: 'ul'|'ol', indent: number }]
  let inTable = false;
  let tableRows = [];
  let quoteBuf = [];

  function closeListsTo(targetIndent = -1) {
    while (listStack.length > 0 && listStack[listStack.length - 1].indent > targetIndent) {
      const top = listStack.pop();
      out.push(`</${top.tag}>`);
    }
  }

  function flushAllLists() {
    closeListsTo(-1);
  }

  function flushQuote() {
    if (!quoteBuf.length) return;
    out.push(`<blockquote>${quoteBuf.map((q) => renderInlineMarkdown(q)).join("<br/>")}</blockquote>`);
    quoteBuf = [];
  }

  function flushTable() {
    if (!inTable) return;
    if (tableRows.length >= 2) {
      const headers = tableRows[0];
      const hasSep = tableRows[1].every((c) => /^:?-{2,}:?$/.test(c));
      const body = hasSep ? tableRows.slice(2) : tableRows.slice(1);
      const isProvTable =
        headers.length === 4 &&
        headers[0].includes("来源") &&
        headers[3].includes("日期");
      const cls = isProvTable ? "md-table prov-table" : "md-table";
      let html =
        `<div class="table-wrap"><table class="${cls}"><thead><tr>` +
        headers.map((c) => `<th>${renderInlineMarkdown(c)}</th>`).join("") +
        "</tr></thead><tbody>";
      for (const r of body) {
        html += "<tr>" + r.map((c) => `<td>${renderInlineMarkdown(c)}</td>`).join("") + "</tr>";
      }
      html += "</tbody></table></div>";
      out.push(html);
    }
    inTable = false;
    tableRows = [];
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const trimmed = line.trim();

    if (/^@@CODEBLOCK_\d+@@$/.test(trimmed)) {
      flushAllLists();
      flushTable();
      flushQuote();
      out.push(trimmed);
      continue;
    }

    // Horizontal rule
    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trimmed)) {
      flushAllLists();
      flushTable();
      flushQuote();
      out.push("<hr/>");
      continue;
    }

    // Markdown table rows
    if (trimmed.startsWith("|") && trimmed.endsWith("|") && trimmed.length > 2) {
      flushAllLists();
      flushQuote();
      const cells = trimmed
        .slice(1, -1)
        .split("|")
        .map((c) => c.trim());
      inTable = true;
      tableRows.push(cells);
      continue;
    } else {
      flushTable();
    }

    if (!trimmed) {
      flushAllLists();
      flushQuote();
      continue;
    }

    // Headings
    const hMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (hMatch) {
      flushAllLists();
      flushQuote();
      const lvl = hMatch[1].length;
      out.push(`<h${lvl}>${renderInlineMarkdown(hMatch[2])}</h${lvl}>`);
      continue;
    }

    // Blockquotes
    if (trimmed.startsWith(">")) {
      flushAllLists();
      quoteBuf.push(trimmed.replace(/^>\s?/, ""));
      continue;
    } else {
      flushQuote();
    }

    // Nested indented UL / OL lists
    const ulMatch = line.match(/^(\s*)[-*]\s+(.+)$/);
    const olMatch = line.match(/^(\s*)\d+\.\s+(.+)$/);
    if (ulMatch || olMatch) {
      const indent = (ulMatch ? ulMatch[1] : olMatch[1]).replace(/\t/g, "  ").length;
      const tag = ulMatch ? "ul" : "ol";
      const content = ulMatch ? ulMatch[2] : olMatch[2];

      if (!listStack.length || indent > listStack[listStack.length - 1].indent) {
        listStack.push({ tag, indent });
        out.push(`<${tag}>`);
      } else {
        closeListsTo(indent);
        if (!listStack.length || listStack[listStack.length - 1].tag !== tag) {
          if (listStack.length && listStack[listStack.length - 1].indent === indent) {
            const top = listStack.pop();
            out.push(`</${top.tag}>`);
          }
          listStack.push({ tag, indent });
          out.push(`<${tag}>`);
        }
      }

      if (tag === "ul" && (content.startsWith("[ ] ") || content.startsWith("[x] ") || content.startsWith("[X] "))) {
        const checked = content.startsWith("[x] ") || content.startsWith("[X] ") ? "checked" : "";
        out.push(
          `<li class="task-item"><input type="checkbox" ${checked} disabled /><span>${renderInlineMarkdown(content.slice(4))}</span></li>`
        );
      } else {
        out.push(`<li>${renderInlineMarkdown(content)}</li>`);
      }
      continue;
    }

    flushAllLists();
    out.push(`<p>${renderInlineMarkdown(trimmed)}</p>`);
  }

  flushAllLists();
  flushTable();
  flushQuote();

  // Phase 3: Restore fenced code blocks
  return out.join("\n").replace(/@@CODEBLOCK_(\d+)@@/g, (_, idx) => codeBlocks[Number(idx)] || "");
}
