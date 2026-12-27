/* View 3: Review, Blog Topic Studio & Interactive Pre-PR Pitfalls Checklist
 *
 * Upgrades:
 * - Weekly Review removes duplicate reflection rendering + supports archive selector & 7/14/30d window
 * - Blog Topic Pool expands table reading container (`wide-table`) to prevent squeezed columns
 * - Checklist parses inline Markdown on section headings (zero raw backticks!) + keeps hash-keyed checkboxes
 * - Prevents orphan character wrap on inline sanitization statistics
 */

import { api, escHtml, hashText, showToast } from "../api.js";
import { renderInlineMarkdown, renderMarkdown, wireCodeCopyButtons } from "../markdown.js";
import { DOMAIN_LABELS, state } from "../state.js";

let onNavigateToWiki = null;
let onRefreshGlobal = null;

export function configureStudioCallbacks({ openWikiCallback, refreshGlobalCallback }) {
  onNavigateToWiki = openWikiCallback;
  onRefreshGlobal = refreshGlobalCallback;
}

export async function loadStudio() {
  try {
    state.studio = await api("/api/studio");
    renderStudio();
  } catch (err) {
    const box = document.getElementById("studioContent");
    if (box) box.innerHTML = `<p class="muted">加载失败：${escHtml(err.message)}</p>`;
  }
}

function getActiveReviewDoc() {
  const reviews = state.studio?.reviews || [];
  if (!reviews.length) return state.studio?.latest_review || null;
  if (state.activeReviewId) {
    const match = reviews.find((r) => r.page_id === state.activeReviewId);
    if (match) return match;
  }
  return reviews[0];
}

function getActiveChecklistDoc() {
  const checklists = state.studio?.checklists || [];
  const targetSlug = `pitfalls-${state.activeChecklistDomain || "all"}`;
  return checklists.find((c) => c.slug === targetSlug) || checklists[0] || null;
}

export function currentStudioMarkdown() {
  if (!state.studio) return "";
  if (state.studioTab === "review") {
    const rev = getActiveReviewDoc();
    return rev ? rev.body_markdown : "";
  }
  if (state.studioTab === "blog") {
    if (state.activeBlogDocId === "pool") {
      return state.studio.topic_pool ? state.studio.topic_pool.body_markdown : "";
    }
    const found = (state.studio.outlines || []).find((o) => o.page_id === state.activeBlogDocId);
    return found ? found.body_markdown : "";
  }
  if (state.studioTab === "pitfalls") {
    const doc = getActiveChecklistDoc();
    return doc ? doc.body_markdown : "";
  }
  return "";
}

function stripDuplicateReflectionSection(rawMd) {
  return String(rawMd || "").replace(
    /##\s*300\s*字个人感悟\s*\n+(?:>[^\n]*\n+)+(?:\*（字数统计：[^\n]*\*\s*\n+)?/,
    ""
  );
}

export function renderStudio() {
  const box = document.getElementById("studioContent");
  const daysSelect = document.getElementById("reviewDaysSelect");
  if (daysSelect) {
    daysSelect.classList.toggle("hidden", state.studioTab !== "review");
    daysSelect.value = String(state.reviewDays || 7);
  }
  if (!box || !state.studio) return;

  if (state.studioTab === "review") {
    const reviews = state.studio.reviews || [];
    const rev = getActiveReviewDoc();
    if (!rev) {
      box.innerHTML = "<p class='muted'>尚未生成周度复盘，点击上方「重新生成当前工坊」即可生成。</p>";
      return;
    }
    const archivePicker =
      reviews.length > 1
        ? `<div class="outline-switcher">
            <label class="muted" for="reviewArchiveSelect">复盘归档：</label>
            <select id="reviewArchiveSelect" class="studio-select">
              ${reviews
                .map(
                  (r) =>
                    `<option value="${escHtml(r.page_id)}" ${r.page_id === rev.page_id ? "selected" : ""}>${escHtml(r.title)} (${escHtml(r.updated_at)})</option>`
                )
                .join("")}
            </select>
          </div>`
        : "";
    const raw = rev.body_no_frontmatter || rev.body_markdown;
    const quoteMatch = raw.match(/##\s*300\s*字个人感悟\s*\n+>\s*([^\n]+)/);
    const spotlight = quoteMatch
      ? `<div class="reflection-spotlight"><strong>300 字个人感悟</strong><br/>${escHtml(quoteMatch[1])}</div>`
      : "";
    const dedupedBody = quoteMatch ? stripDuplicateReflectionSection(raw) : raw;
    box.innerHTML = `${archivePicker}${spotlight}<div class="md-body">${renderMarkdown(dedupedBody)}</div>`;
    document.getElementById("reviewArchiveSelect")?.addEventListener("change", (ev) => {
      state.activeReviewId = ev.target.value;
      renderStudio();
    });
  } else if (state.studioTab === "blog") {
    const pool = state.studio.topic_pool;
    const outlines = state.studio.outlines || [];
    const switcher = `
      <div class="outline-switcher">
        <button class="chip ${state.activeBlogDocId === "pool" ? "active" : ""}" data-bdoc="pool">优先级选题池</button>
        ${outlines
          .map(
            (o, i) =>
              `<button class="chip ${state.activeBlogDocId === o.page_id ? "active" : ""}" data-bdoc="${escHtml(o.page_id)}">深度大纲 #${i + 1}</button>`
          )
          .join("")}
      </div>`;
    const isPool = state.activeBlogDocId === "pool";
    const doc = isPool
      ? pool
      : outlines.find((o) => o.page_id === state.activeBlogDocId) || pool;
    box.innerHTML =
      switcher +
      (doc
        ? `<div class="md-body ${isPool ? "wide-table" : ""}">${renderMarkdown(doc.body_no_frontmatter || doc.body_markdown)}</div>`
        : "<p class='muted'>暂无博客选题草稿。</p>");
    box.querySelectorAll("[data-bdoc]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeBlogDocId = btn.dataset.bdoc;
        renderStudio();
      });
    });
  } else if (state.studioTab === "pitfalls") {
    const chk = getActiveChecklistDoc();
    if (!chk) {
      box.innerHTML = "<p class='muted'>暂无避坑自查清单。</p>";
      return;
    }
    renderInteractiveChecklist(box, chk);
  }

  wireCodeCopyButtons(box, () => showToast("已复制代码块"));

  box.querySelectorAll("[data-wikilink]").forEach((a) => {
    a.addEventListener("click", (ev) => {
      ev.preventDefault();
      if (onNavigateToWiki) onNavigateToWiki(a.dataset.wikilink);
    });
  });
}

function parseChecklistItems(rawMd) {
  const lines = String(rawMd || "").split("\n");
  const blocks = [];
  let title = "";
  let currentSection = "";

  for (const line of lines) {
    if (line.startsWith("# ")) {
      title = line.slice(2).trim();
    } else if (line.startsWith("## ")) {
      currentSection = line.slice(3).trim();
      blocks.push({ kind: "heading", text: currentSection });
    } else if (line.startsWith("- [ ] ") || line.startsWith("- [x] ")) {
      const txt = line.slice(6).trim();
      const sevMatch = txt.match(/`\[(CRITICAL|HIGH|MEDIUM|LOW)\]`/i);
      const severity = sevMatch ? sevMatch[1].toUpperCase() : "MEDIUM";
      const key = `chk_${hashText(txt)}`;
      blocks.push({ kind: "item", key, severity, text: txt, section: currentSection });
    }
  }
  return { title, blocks };
}

function renderInteractiveChecklist(container, doc) {
  const raw = doc.body_no_frontmatter || doc.body_markdown;
  const savedKey = `wiki_chk_v2_${doc.slug}`;
  let savedState = {};
  try {
    savedState = JSON.parse(localStorage.getItem(savedKey) || "{}");
  } catch {
    savedState = {};
  }

  const { title, blocks } = parseChecklistItems(raw);
  const sevFilter = state.activeChecklistSeverity || "all";
  const allItems = blocks.filter((b) => b.kind === "item");
  const visibleItems =
    sevFilter === "all" ? allItems : allItems.filter((it) => it.severity === sevFilter);

  const total = visibleItems.length;
  const checkedCount = visibleItems.filter((it) => Boolean(savedState[it.key])).length;
  const pct = total ? Math.round((checkedCount / total) * 100) : 0;

  const domainMap = { all: "全领域", ...(state.studio?.domains || DOMAIN_LABELS) };
  const domainOptions = Object.entries(domainMap)
    .map(
      ([k, label]) =>
        `<option value="${escHtml(k)}" ${state.activeChecklistDomain === k ? "selected" : ""}>${escHtml(label)} (${escHtml(k)})</option>`
    )
    .join("");

  const sectionsHtml = [];
  if (title) {
    sectionsHtml.push(`<h1 style="font-family:var(--font-serif);margin-top:0">${renderInlineMarkdown(title)}</h1>`);
  }

  let pendingHeading = null;
  for (const blk of blocks) {
    if (blk.kind === "heading") {
      pendingHeading = blk.text;
    } else if (blk.kind === "item") {
      if (sevFilter !== "all" && blk.severity !== sevFilter) continue;
      if (pendingHeading) {
        sectionsHtml.push(`<h2 style="font-family:var(--font-serif);margin-top:22px">${renderInlineMarkdown(pendingHeading)}</h2>`);
        pendingHeading = null;
      }
      const done = Boolean(savedState[blk.key]);
      sectionsHtml.push(`
        <div class="chk-row ${done ? "done" : ""}" data-chk-key="${escHtml(blk.key)}">
          <input type="checkbox" id="${escHtml(blk.key)}" ${done ? "checked" : ""} />
          <label for="${escHtml(blk.key)}">${renderInlineMarkdown(blk.text)}</label>
        </div>`);
    }
  }

  if (!visibleItems.length) {
    sectionsHtml.push("<p class='muted'>当前领域与严重度筛选下暂无检查条目。</p>");
  }

  container.innerHTML = `
    <div class="checklist-controls">
      <div class="filter-group">
        <label class="muted" for="chkDomainSelect">领域切换：</label>
        <select id="chkDomainSelect">${domainOptions}</select>
      </div>
      <div class="filter-group" id="chkSeverityFilters">
        ${["all", "CRITICAL", "HIGH", "MEDIUM"]
          .map(
            (sev) =>
              `<button class="chip ${sevFilter === sev ? "active" : ""}" data-sev="${sev}">${sev === "all" ? "全部级别" : sev}</button>`
          )
          .join("")}
      </div>
    </div>

    <div class="checklist-progress">
      <strong>PR 自查进度：${checkedCount} / ${total} (${pct}%)</strong>
      <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
      <button class="btn btn-secondary btn-sm" id="exportCheckedMdBtn">导出勾选 Markdown</button>
      <button class="btn btn-ghost btn-sm" id="resetChkBtn">重置勾选</button>
    </div>

    <div class="md-body">${sectionsHtml.join("")}</div>
  `;

  document.getElementById("chkDomainSelect")?.addEventListener("change", async (ev) => {
    const nextDom = ev.target.value;
    state.activeChecklistDomain = nextDom;
    const expectedSlug = `pitfalls-${nextDom}`;
    const exists = (state.studio?.checklists || []).some((c) => c.slug === expectedSlug);
    if (!exists) {
      try {
        showToast(`正在生成 ${nextDom} 领域避坑清单...`);
        await api("/api/actions/generate", {
          method: "POST",
          body: JSON.stringify({ target: "pitfalls", domain: nextDom }),
        });
        await loadStudio();
        if (onRefreshGlobal) await onRefreshGlobal();
        return;
      } catch (err) {
        showToast(`生成清单失败：${err.message}`);
      }
    }
    renderStudio();
  });

  container.querySelectorAll("#chkSeverityFilters .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      state.activeChecklistSeverity = chip.dataset.sev;
      renderStudio();
    });
  });

  container.querySelectorAll(".chk-row input[type='checkbox']").forEach((cb) => {
    cb.addEventListener("change", () => {
      const row = cb.closest(".chk-row");
      const key = row.dataset.chkKey;
      savedState[key] = cb.checked;
      localStorage.setItem(savedKey, JSON.stringify(savedState));
      renderStudio();
    });
  });

  document.getElementById("resetChkBtn")?.addEventListener("click", () => {
    localStorage.removeItem(savedKey);
    renderStudio();
  });

  document.getElementById("exportCheckedMdBtn")?.addEventListener("click", async () => {
    const outLines = [
      `# ${title || "PR 自查清单"}`,
      "",
      `> 导出时间：${new Date().toISOString().slice(0, 19).replace("T", " ")} UTC ｜ 完成度：${checkedCount}/${total} (${pct}%)`,
      "",
    ];
    let lastSec = "";
    for (const it of visibleItems) {
      if (it.section && it.section !== lastSec) {
        outLines.push(`## ${it.section}`, "");
        lastSec = it.section;
      }
      const mark = savedState[it.key] ? "x" : " ";
      outLines.push(`- [${mark}] ${it.text}`);
    }
    const mdText = outLines.join("\n") + "\n";
    try {
      await navigator.clipboard.writeText(mdText);
      showToast(`已复制带勾选状态的 PR 自查 Markdown（${checkedCount}/${total}）`);
    } catch {
      const blob = new Blob([mdText], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${doc.slug}-checked.md`;
      a.click();
      URL.revokeObjectURL(url);
      showToast("已下载勾选状态 Markdown 文件");
    }
  });
}
