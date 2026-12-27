/* View 2: Wiki Reader, Hybrid FTS5 + PPR Search, Context Pack Export, & Unified HUMAN Notes Editor */

import { api, escHtml, showToast } from "../api.js";
import { highlightTermsHtml, renderMarkdown, wireCodeCopyButtons } from "../markdown.js";
import { state, TYPE_LABELS } from "../state.js";

let onHashSync = null;
let onSwitchToWiki = null;
let onDataMutated = null;
let onJumpToGraphNode = null;
let triggerActiveSearchFn = null;

export function configureWikiCallbacks({ hashSync, switchToWiki, dataMutated, jumpToGraphNode }) {
  onHashSync = hashSync;
  onSwitchToWiki = switchToWiki;
  onDataMutated = dataMutated;
  onJumpToGraphNode = jumpToGraphNode;
}

export function setMobileWikiSidebar(open) {
  state.mobileWikiSidebarOpen = Boolean(open);
  const sidebar = document.getElementById("wikiSidebar");
  const toggleBtn = document.getElementById("mobileWikiDrawerToggle");
  if (sidebar) sidebar.classList.toggle("mobile-open", state.mobileWikiSidebarOpen);
  if (toggleBtn) {
    toggleBtn.setAttribute("aria-expanded", state.mobileWikiSidebarOpen ? "true" : "false");
    toggleBtn.textContent = state.mobileWikiSidebarOpen
      ? "收起词条目录"
      : `切换词条目录与检索 (${state.pages.length})`;
  }
}

export function triggerActiveSearch() {
  if (triggerActiveSearchFn) triggerActiveSearchFn();
}

export function renderPageList() {
  const container = document.getElementById("wikiPageList");
  if (!container) return;
  const filtered = state.wikiTypeFilter
    ? state.pages.filter((p) => p.page_type === state.wikiTypeFilter)
    : state.pages;
  const toggleBtn = document.getElementById("mobileWikiDrawerToggle");
  if (toggleBtn && !state.mobileWikiSidebarOpen) {
    toggleBtn.textContent = `切换词条目录与检索 (${filtered.length})`;
  }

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
    const go = () => {
      openWikiPage(el.dataset.pageId);
      setMobileWikiSidebar(false);
    };
    el.addEventListener("click", go);
    el.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        go();
      }
    });
  });
}

function renderHumanNotesSection(page, isEditing = false) {
  const humanNotes = page.human_notes || "";
  const managedBadge = `<span class="badge">${escHtml(page.managed_by || "auto")}${page.locked ? " · locked" : ""}</span>`;

  if (isEditing) {
    return `
      <section class="human-notes-panel editing" aria-label="编辑个人补充笔记">
        <div class="human-notes-head">
          <h3>编辑个人补充笔记（HUMAN 区块 · 重编译永久保留）</h3>
          ${managedBadge}
        </div>
        <textarea id="humanNotesInput" class="human-notes-textarea" placeholder="在此补充你的实战反思、反例或修订批注（Markdown）。支持 ⌘S / Ctrl+S 快速保存。">${escHtml(humanNotes)}</textarea>
        <div class="human-notes-actions">
          <span class="muted">提交前自动经 Sanitizer 强脱敏 · ⌘S / Ctrl+S 快捷保存</span>
          <div class="human-notes-btns">
            <button type="button" class="btn btn-ghost btn-sm" id="cancelHumanNotesBtn">取消</button>
            <button type="button" class="btn btn-primary btn-sm" id="saveHumanNotesBtn">保存个人笔记</button>
          </div>
        </div>
      </section>`;
  }

  return `
    <section class="human-notes-panel" aria-label="个人补充与批注">
      <div class="human-notes-head">
        <h3>个人补充与批注 (HUMAN)</h3>
        <div class="human-notes-btns">
          ${managedBadge}
          <button type="button" class="btn btn-secondary btn-sm" id="editHumanNotesBtn">${humanNotes ? "编辑批注" : "+ 添加批注"}</button>
        </div>
      </div>
      ${
        humanNotes
          ? `<div class="md-body human-notes-rendered">${renderMarkdown(humanNotes)}</div>`
          : `<p class="muted" style="margin:0">暂无手工批注。点击「+ 添加批注」可记录反例、实战心得或修订意见，重新蒸馏编译时永久保留。</p>`
      }
    </section>`;
}

function wireHumanNotesInteractions(reader, page) {
  const host = reader.querySelector("#humanNotesHost");
  if (!host) return;

  const enterEdit = () => {
    host.innerHTML = renderHumanNotesSection(page, true);
    const textarea = host.querySelector("#humanNotesInput");
    textarea?.focus();

    const doSave = async () => {
      const btn = host.querySelector("#saveHumanNotesBtn");
      if (!btn || btn.disabled) return;
      btn.disabled = true;
      btn.textContent = "保存中...";
      try {
        const res = await api("/api/page/notes", {
          method: "PUT",
          body: JSON.stringify({ page_id: page.page_id, notes: textarea.value }),
        });
        showToast(`已保存个人笔记（managed_by: ${res.page.managed_by}）`);
        if (onDataMutated) await onDataMutated();
        await openWikiPage(page.page_id, false);
      } catch (err) {
        showToast(`保存失败：${err.message}`);
        btn.disabled = false;
        btn.textContent = "保存个人笔记";
      }
    };

    host.querySelector("#saveHumanNotesBtn")?.addEventListener("click", doSave);
    host.querySelector("#cancelHumanNotesBtn")?.addEventListener("click", () => {
      host.innerHTML = renderHumanNotesSection(page, false);
      wireHumanNotesInteractions(reader, page);
    });
    textarea?.addEventListener("keydown", (ev) => {
      if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "s") {
        ev.preventDefault();
        doSave();
      } else if (ev.key === "Escape") {
        host.innerHTML = renderHumanNotesSection(page, false);
        wireHumanNotesInteractions(reader, page);
      }
    });
  };

  host.querySelector("#editHumanNotesBtn")?.addEventListener("click", enterEdit);
  host.querySelectorAll("[data-wikilink]").forEach((a) => {
    a.addEventListener("click", (ev) => {
      ev.preventDefault();
      openWikiPage(a.dataset.wikilink);
    });
  });
  wireCodeCopyButtons(host, () => showToast("已复制代码块"));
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

    const mobileTitle = document.getElementById("mobileWikiCurrentTitle");
    if (mobileTitle) mobileTitle.textContent = p.title;

    const reader = document.getElementById("wikiReader");
    const autoMd = p.auto_markdown || p.body_no_frontmatter || p.body_markdown;
    const isCoreGraphNode = ["concept", "pattern", "decision"].includes(p.page_type);

    reader.innerHTML = `
      <div class="reader-toolbar">
        <span class="reader-path"><code>${escHtml(p.page_id)}</code> · ${escHtml(TYPE_LABELS[p.page_type] || p.page_type)}</span>
        <div class="reader-toolbar-actions">
          ${isCoreGraphNode ? `<button type="button" class="btn btn-ghost btn-sm" id="locateInGraphBtn">在图谱定位</button>` : ""}
          <button type="button" class="btn btn-secondary btn-sm" id="copyContextPackBtn" title="复制含本页 + 一跳相邻节点的 Agent Context Pack">复制 Context Pack</button>
          <button type="button" class="btn btn-ghost btn-sm" id="copyPageMdBtn">复制 Markdown</button>
        </div>
      </div>
      <div class="md-body">${renderMarkdown(autoMd)}</div>
      <div id="humanNotesHost">${renderHumanNotesSection(p, false)}</div>
    `;

    wireCodeCopyButtons(reader, () => showToast("已复制代码块"));
    wireHumanNotesInteractions(reader, p);

    reader.querySelectorAll(".md-body [data-wikilink]").forEach((a) => {
      a.addEventListener("click", (ev) => {
        ev.preventDefault();
        openWikiPage(a.dataset.wikilink);
      });
    });

    document.getElementById("locateInGraphBtn")?.addEventListener("click", () => {
      if (onJumpToGraphNode) onJumpToGraphNode(p.page_id);
    });

    document.getElementById("copyPageMdBtn")?.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(p.body_markdown || autoMd);
        showToast("已复制当前卡片 Markdown");
      } catch {
        showToast("浏览器拒绝剪贴板权限");
      }
    });

    document.getElementById("copyContextPackBtn")?.addEventListener("click", async (ev) => {
      const btn = ev.currentTarget;
      btn.disabled = true;
      try {
        const pack = await api(`/api/export/context-pack?page=${encodeURIComponent(p.page_id)}`);
        await navigator.clipboard.writeText(pack.markdown);
        showToast(`已复制 Agent Context Pack（含 ${pack.included_count} 篇关联卡片，约 ${pack.approx_tokens} tokens）`);
      } catch (err) {
        showToast(`导出 Context Pack 失败：${err.message}`);
      } finally {
        btn.disabled = false;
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
    setMobileWikiSidebar(false);

    const mobileTitle = document.getElementById("mobileWikiCurrentTitle");
    if (mobileTitle) mobileTitle.textContent = `[源] ${src.title}`;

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
    wireCodeCopyButtons(reader, () => showToast("已复制代码块"));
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

  const runSearch = async () => {
    const q = input.value.trim();
    if (!q) {
      panel.classList.add("hidden");
      lat.textContent = "";
      return;
    }
    const t0 = performance.now();
    try {
      const typeParam = state.wikiTypeFilter
        ? `&type=${encodeURIComponent(state.wikiTypeFilter)}`
        : "";
      const res = await api(`/api/search?q=${encodeURIComponent(q)}&limit=12${typeParam}`);
      const ms = (performance.now() - t0).toFixed(1);
      const modeTag = res.match_mode === "fts_or_fallback" ? " (OR 降级)" : "";
      const pprCount = (res.graph_related || []).length;
      const pprTag = pprCount ? ` · PPR 联想 ${pprCount} 篇` : "";
      lat.textContent = `FTS5 命中 ${res.wiki_hits.length} 篇${pprTag} / ${res.source_hits.length} 份源${modeTag} · ${ms} ms`;
      panel.classList.remove("hidden");

      if (!res.wiki_hits.length && !pprCount && !res.source_hits.length) {
        panel.innerHTML = "<div class='search-hit'>无匹配结果</div>";
        return;
      }

      const terms = res.match_terms || [];
      const sections = [];
      if (res.wiki_hits.length) {
        sections.push("<div class='search-group-label'>Wiki 卡片（FTS5 + RRF 融合排序）</div>");
        sections.push(
          res.wiki_hits
            .map(
              (h) => `
            <div class="search-hit" tabindex="0" role="button" data-hit-page="${escHtml(h.page_id)}">
              <div class="search-hit-title">[${escHtml(h.page_type)}] ${highlightTermsHtml(h.title, terms)}</div>
              <div class="search-hit-snippet">${highlightTermsHtml(h.snippet || h.description || "", terms)}</div>
            </div>`
            )
            .join("")
        );
      }

      if (pprCount) {
        sections.push("<div class='search-group-label'>图谱多跳联想（HippoRAG PPR）</div>");
        sections.push(
          res.graph_related
            .map(
              (g) => `
            <div class="search-hit ppr-hit" tabindex="0" role="button" data-hit-page="${escHtml(g.page_id)}">
              <div class="search-hit-title">[${escHtml(g.page_type)}] ${escHtml(g.title)} <span class="muted">PPR ${g.ppr_score}</span></div>
              <div class="search-hit-snippet">${
                (g.via_titles || []).length ? `经由 ${escHtml(g.via_titles.join(" / "))} 关联 · ` : ""
              }${escHtml(g.description || "")}</div>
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
              <div class="search-hit-title">[${escHtml(s.source_kind)}] ${highlightTermsHtml(s.title, terms)}</div>
              <div class="search-hit-snippet">${highlightTermsHtml(s.snippet || "", terms)}</div>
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
          setMobileWikiSidebar(false);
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
          setMobileWikiSidebar(false);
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
  };

  triggerActiveSearchFn = () => {
    if (input.value.trim()) runSearch();
  };

  input.addEventListener("input", () => {
    clearTimeout(timer);
    timer = setTimeout(runSearch, 140);
  });

  input.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") {
      panel.classList.add("hidden");
      input.blur();
    }
  });

  document.addEventListener("click", (ev) => {
    if (!panel.classList.contains("hidden")) {
      const inside = ev.target.closest("#searchResultsPanel") || ev.target.closest(".search-box");
      if (!inside) panel.classList.add("hidden");
    }
  });

  document.addEventListener("keydown", (ev) => {
    const tag = document.activeElement?.tagName || "";
    if (ev.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(tag)) {
      ev.preventDefault();
      if (onSwitchToWiki) onSwitchToWiki();
      setMobileWikiSidebar(true);
      input.focus();
    }
  });
}
