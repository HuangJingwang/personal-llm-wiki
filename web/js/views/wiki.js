/* View 2: Wiki Reader, Grouped FTS5 Search (Wiki + Sanitized Sources), & HUMAN Notes Editor */

import { api, escHtml, showToast } from "../api.js";
import { renderMarkdown } from "../markdown.js";
import { state, TYPE_LABELS } from "../state.js";

let onHashSync = null;
let onSwitchToWiki = null;
let onDataMutated = null;

export function configureWikiCallbacks({ hashSync, switchToWiki, dataMutated }) {
  onHashSync = hashSync;
  onSwitchToWiki = switchToWiki;
  onDataMutated = dataMutated;
}

export function renderPageList() {
  const container = document.getElementById("wikiPageList");
  if (!container) return;
  const filtered = state.wikiTypeFilter
    ? state.pages.filter((p) => p.page_type === state.wikiTypeFilter)
    : state.pages;
  container.innerHTML = filtered
    .map(
      (p) => `
    <div class="page-item ${state.activePage && !state.activeSourcePreview && state.activePage.page_id === p.page_id ? "active" : ""}" tabindex="0" role="button" data-page-id="${escHtml(p.page_id)}">
      <div class="page-item-title">${escHtml(p.title)}</div>
      <div class="page-item-sub">${escHtml(p.page_type)} · ${escHtml(p.domain)} · ${p.sources_count} 源${p.managed_by && p.managed_by !== "auto" ? ` · ${escHtml(p.managed_by)}` : ""}</div>
    </div>`
    )
    .join("");

  container.querySelectorAll(".page-item").forEach((el) => {
    const go = () => openWikiPage(el.dataset.pageId);
    el.addEventListener("click", go);
    el.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        go();
      }
    });
  });
}

export async function openWikiPage(pageId, updateHash = true) {
  try {
    const p = await api(`/api/page?id=${encodeURIComponent(pageId)}`);
    state.activePage = p;
    state.activeSourcePreview = null;
    renderPageList();
    if (updateHash && onHashSync) {
      onHashSync(`wiki/page=${encodeURIComponent(p.page_id)}`);
    }

    const reader = document.getElementById("wikiReader");
    const autoMd = p.auto_markdown || p.body_no_frontmatter || p.body_markdown;
    const humanNotes = p.human_notes || "";
    const humanRendered = humanNotes
      ? `<div class="md-body" style="margin-top:20px;padding-top:16px;border-top:1px dashed var(--border-strong)"><h2>个人补充与批注 (HUMAN)</h2>${renderMarkdown(humanNotes)}</div>`
      : "";

    reader.innerHTML = `
      <div class="md-body">${renderMarkdown(autoMd)}</div>
      ${humanRendered}
      <section class="human-notes-panel" aria-label="编辑个人补充笔记">
        <div class="human-notes-head">
          <h3>个人补充笔记（HUMAN 区块 · 重编译永久保留）</h3>
          <span class="badge">${escHtml(p.managed_by || "auto")}${p.locked ? " · locked" : ""}</span>
        </div>
        <textarea id="humanNotesInput" class="human-notes-textarea" placeholder="在此补充你的实战反思、反例或修订批注（Markdown）。点击保存后自动写入 HUMAN 区块并标记 managed_by: hybrid。">${escHtml(humanNotes)}</textarea>
        <div class="human-notes-actions">
          <span class="muted">提交内容将自动经过 Sanitizer 脱敏并原子写回磁盘</span>
          <button class="btn btn-primary btn-sm" id="saveHumanNotesBtn">保存个人笔记</button>
        </div>
      </section>
    `;

    reader.querySelectorAll("[data-wikilink]").forEach((a) => {
      a.addEventListener("click", (ev) => {
        ev.preventDefault();
        openWikiPage(a.dataset.wikilink);
      });
    });

    document.getElementById("saveHumanNotesBtn")?.addEventListener("click", async (ev) => {
      const btn = ev.currentTarget;
      const textarea = document.getElementById("humanNotesInput");
      btn.disabled = true;
      btn.textContent = "保存中...";
      try {
        const res = await api("/api/page/notes", {
          method: "PUT",
          body: JSON.stringify({ page_id: p.page_id, notes: textarea.value }),
        });
        showToast(`已保存个人笔记（managed_by: ${res.page.managed_by}）`);
        if (onDataMutated) await onDataMutated();
        await openWikiPage(p.page_id, false);
      } catch (err) {
        showToast(`保存失败：${err.message}`);
      } finally {
        btn.disabled = false;
        btn.textContent = "保存个人笔记";
      }
    });

    document.getElementById("okfTrustSignals").innerHTML = `
      <div class="meta-kv"><span>类型</span><strong>${escHtml(TYPE_LABELS[p.page_type] || p.page_type)}</strong></div>
      <div class="meta-kv"><span>维护模式</span><strong>${escHtml(p.managed_by || "auto")}${p.locked ? " (locked)" : ""}</strong></div>
      <div class="meta-kv"><span>状态</span><strong>${escHtml(p.status)}</strong></div>
      <div class="meta-kv"><span>信任度</span><strong>${escHtml(p.confidence)}</strong></div>
      <div class="meta-kv"><span>最近活跃</span><strong>${escHtml(p.updated_at)}</strong></div>
      <div class="meta-kv"><span>核验日期</span><strong>${escHtml(p.last_verified)}</strong></div>
    `;

    const blBox = document.getElementById("backlinksBox");
    if (p.backlinks && p.backlinks.length) {
      blBox.innerHTML = p.backlinks
        .map(
          (b) =>
            `<button class="meta-link-btn" data-open-page="${escHtml(b.source_page_id)}">← ${escHtml(b.title)} <span class="muted">(${escHtml(b.relation)})</span></button>`
        )
        .join("");
      blBox.querySelectorAll("[data-open-page]").forEach((btn) => {
        btn.addEventListener("click", () => openWikiPage(btn.dataset.openPage));
      });
    } else {
      blBox.innerHTML = "<span class='meta-empty'>暂无反向链接</span>";
    }

    const provBox = document.getElementById("provenanceBox");
    if (p.provenance && p.provenance.length) {
      provBox.innerHTML = p.provenance
        .map(
          (pr) => `
        <div class="prov-item">
          <button class="meta-link-btn" data-open-source="${escHtml(pr.source_id)}">
            <div><strong>${escHtml(pr.title)}</strong></div>
            <div class="prov-id">${escHtml(pr.source_id)} · ${escHtml(pr.date || "")}</div>
          </button>
        </div>`
        )
        .join("");
      provBox.querySelectorAll("[data-open-source]").forEach((btn) => {
        btn.addEventListener("click", () => openSourcePreview(btn.dataset.openSource));
      });
    } else {
      provBox.innerHTML = "<span class='meta-empty'>暂无来源</span>";
    }
  } catch (err) {
    showToast(`打开页面失败: ${err.message}`);
  }
}

export async function openSourcePreview(sourceId) {
  try {
    const src = await api(`/api/source?id=${encodeURIComponent(sourceId)}`);
    state.activeSourcePreview = src;
    renderPageList();

    const reader = document.getElementById("wikiReader");
    reader.innerHTML = `
      <div class="source-preview-banner">
        <div>
          <strong>原始脱敏来源预览</strong> · <code>${escHtml(src.source_id)}</code> (${escHtml(src.source_kind)} · ${escHtml(src.domain)} · 脱敏 ${src.sanitized_redactions || 0} 处)
        </div>
        ${
          state.activePage
            ? `<button class="btn btn-sm btn-secondary" id="backToWikiPageBtn">返回 Wiki 卡片</button>`
            : ""
        }
      </div>
      <div class="md-body">
        <h1>${escHtml(src.title)}</h1>
        <blockquote><strong>来源引用</strong>：<code>${escHtml(src.source_ref)}</code> ｜ <strong>日期</strong>：<code>${escHtml(src.published_at || src.updated_at || "-")}</code> ｜ <strong>标签</strong>：${(src.tags || []).map((t) => `<code>${escHtml(t)}</code>`).join(" ") || "无"}</blockquote>
        ${renderMarkdown(src.body_markdown)}
      </div>
    `;
    document.getElementById("backToWikiPageBtn")?.addEventListener("click", () => {
      if (state.activePage) openWikiPage(state.activePage.page_id, false);
    });
  } catch (err) {
    showToast(`加载脱敏来源失败：${err.message}`);
  }
}

export function initFtsSearch() {
  const input = document.getElementById("ftsInput");
  const panel = document.getElementById("searchResultsPanel");
  const lat = document.getElementById("searchLatency");
  if (!input || !panel || !lat) return;
  let timer = null;

  input.addEventListener("input", () => {
    clearTimeout(timer);
    const q = input.value.trim();
    if (!q) {
      panel.classList.add("hidden");
      lat.textContent = "";
      return;
    }
    timer = setTimeout(async () => {
      const t0 = performance.now();
      try {
        const res = await api(`/api/search?q=${encodeURIComponent(q)}&limit=12`);
        const ms = (performance.now() - t0).toFixed(1);
        const modeTag = res.match_mode === "fts_or_fallback" ? " (OR 降级)" : "";
        lat.textContent = `FTS5 命中 ${res.wiki_hits.length} 篇 Wiki / ${res.source_hits.length} 份源${modeTag} · ${ms} ms`;
        panel.classList.remove("hidden");

        if (!res.wiki_hits.length && !res.source_hits.length) {
          panel.innerHTML = "<div class='search-hit'>无匹配结果</div>";
          return;
        }

        const sections = [];
        if (res.wiki_hits.length) {
          sections.push("<div class='search-group-label'>Wiki 卡片</div>");
          sections.push(
            res.wiki_hits
              .map(
                (h) => `
              <div class="search-hit" tabindex="0" role="button" data-hit-page="${escHtml(h.page_id)}">
                <div class="search-hit-title">[${escHtml(h.page_type)}] ${escHtml(h.title)}</div>
                <div class="search-hit-snippet">${escHtml(h.snippet || h.description || "")}</div>
              </div>`
              )
              .join("")
          );
        }

        if (res.source_hits.length) {
          sections.push("<div class='search-group-label'>原始脱敏来源（点击预览正文）</div>");
          sections.push(
            res.source_hits
              .map(
                (s) => `
              <div class="search-hit" tabindex="0" role="button" data-hit-source="${escHtml(s.source_id)}">
                <div class="search-hit-title">[${escHtml(s.source_kind)}] ${escHtml(s.title)}</div>
                <div class="search-hit-snippet">${escHtml(s.snippet || "")}</div>
              </div>`
              )
              .join("")
          );
        }

        panel.innerHTML = sections.join("");

        panel.querySelectorAll("[data-hit-page]").forEach((el) => {
          const go = () => {
            openWikiPage(el.dataset.hitPage);
            panel.classList.add("hidden");
          };
          el.addEventListener("click", go);
          el.addEventListener("keydown", (ev) => {
            if (ev.key === "Enter" || ev.key === " ") {
              ev.preventDefault();
              go();
            }
          });
        });

        panel.querySelectorAll("[data-hit-source]").forEach((el) => {
          const go = () => {
            openSourcePreview(el.dataset.hitSource);
            panel.classList.add("hidden");
          };
          el.addEventListener("click", go);
          el.addEventListener("keydown", (ev) => {
            if (ev.key === "Enter" || ev.key === " ") {
              ev.preventDefault();
              go();
            }
          });
        });
      } catch (err) {
        lat.textContent = `检索出错: ${err.message}`;
      }
    }, 150);
  });

  document.addEventListener("keydown", (ev) => {
    const tag = document.activeElement?.tagName || "";
    if (ev.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(tag)) {
      ev.preventDefault();
      if (onSwitchToWiki) onSwitchToWiki();
      input.focus();
    }
  });
}
