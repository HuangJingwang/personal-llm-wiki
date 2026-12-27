/* Global Command Palette (⌘K / Ctrl+K) & Grounded Graph-RAG "Ask Your Wiki" */

import { api, escHtml, showToast } from "./api.js";
import { highlightTermsHtml, renderMarkdown, wireCodeCopyButtons } from "./markdown.js";
import { state, TYPE_LABELS } from "./state.js";

let callbacks = {
  openWikiPage: null,
  openSourcePreview: null,
  switchView: null,
  copyLlmsTxt: null,
  openInboxModal: null,
  refreshAll: null,
};

let activeTab = "ask";
let jumpItems = [];
let jumpSelectedIdx = 0;
let lastAskPayload = null;

export function configureCommandPalette(cbs) {
  callbacks = { ...callbacks, ...cbs };
}

export function openCommandPalette(initialTab = "ask") {
  const modal = document.getElementById("cmdModal");
  if (!modal) return;
  modal.classList.remove("hidden");
  switchCmdTab(initialTab);
}

export function closeCommandPalette() {
  document.getElementById("cmdModal")?.classList.add("hidden");
}

function switchCmdTab(tab) {
  activeTab = tab === "jump" ? "jump" : "ask";
  document.querySelectorAll("[data-cmd-tab]").forEach((btn) => {
    const isAct = btn.dataset.cmdTab === activeTab;
    btn.classList.toggle("active", isAct);
    btn.setAttribute("aria-selected", isAct ? "true" : "false");
  });
  document.getElementById("cmdPaneAsk")?.classList.toggle("hidden", activeTab !== "ask");
  document.getElementById("cmdPaneJump")?.classList.toggle("hidden", activeTab !== "jump");

  if (activeTab === "ask") {
    document.getElementById("askWikiInput")?.focus();
  } else {
    const inp = document.getElementById("cmdJumpInput");
    if (inp) {
      inp.focus();
      renderJumpList(inp.value.trim());
    }
  }
}

async function runAskWiki(question) {
  const resBox = document.getElementById("askWikiResult");
  const submitBtn = document.getElementById("askWikiSubmitBtn");
  if (!resBox || !question) return;

  if (submitBtn) {
    submitBtn.disabled = true;
    submitBtn.textContent = "检索中...";
  }
  resBox.innerHTML = "<p class='muted'>正在执行 FTS5 BM25 + HippoRAG PPR 多跳图谱扩散检索...</p>";

  try {
    const mode = state.llmConfigured ? "llm" : "local";
    const data = await api("/api/ask", {
      method: "POST",
      body: JSON.stringify({ question, mode }),
    });
    lastAskPayload = data;
    const stats = data.retrieval_stats || {};
    const directCites = (data.citations_wiki || []).filter((c) => c.via === "direct");
    const pprCites = (data.citations_wiki || []).filter((c) => c.via === "ppr_multihop");
    const srcCites = data.citations_sources || [];

    const badges = [
      `模式: ${data.mode === "llm" ? "LLM 增强" : "离线 Graph-RAG"}`,
      `FTS5 命中 ${stats.fts_wiki_hits || 0} 篇`,
      `PPR 多跳联想 ${stats.ppr_multihop_hits || 0} 篇`,
      `原始源 ${stats.source_hits || 0} 份`,
      `${stats.latency_ms ?? 0} ms`,
    ];

    resBox.innerHTML = `
      <div class="ask-meta-bar">
        <div class="ask-badges">${badges.map((b) => `<span class="badge">${escHtml(b)}</span>`).join("")}</div>
        <div class="ask-result-actions">
          <button type="button" class="btn btn-ghost btn-sm" id="copyAskAnswerBtn">复制回答</button>
          <button type="button" class="btn btn-secondary btn-sm" id="saveAskInboxBtn">存入 Inbox</button>
        </div>
      </div>
      <div class="md-body ask-answer-body">${renderMarkdown(data.answer_markdown)}</div>
      ${
        directCites.length || pprCites.length || srcCites.length
          ? `<div class="ask-citations">
              ${
                directCites.length
                  ? `<div class="ask-cite-group"><strong>直接命中卡片：</strong>${directCites
                      .map(
                        (c) =>
                          `<button type="button" class="wikilink-chip" data-ask-page="${escHtml(c.page_id)}">${escHtml(c.title)}</button>`
                      )
                      .join(" ")}</div>`
                  : ""
              }
              ${
                pprCites.length
                  ? `<div class="ask-cite-group"><strong>PPR 多跳关联：</strong>${pprCites
                      .map(
                        (c) =>
                          `<button type="button" class="wikilink-chip ppr-chip" data-ask-page="${escHtml(c.page_id)}" title="PPR 关联分 ${c.score}">${escHtml(c.title)}</button>`
                      )
                      .join(" ")}</div>`
                  : ""
              }
              ${
                srcCites.length
                  ? `<div class="ask-cite-group"><strong>原始脱敏证据：</strong>${srcCites
                      .map(
                        (s) =>
                          `<button type="button" class="mini-pill" data-ask-source="${escHtml(s.source_id)}">${escHtml(s.title)}</button>`
                      )
                      .join(" ")}</div>`
                  : ""
              }
            </div>`
          : ""
      }
    `;

    wireCodeCopyButtons(resBox, () => showToast("已复制代码块"));

    resBox.querySelectorAll("[data-wikilink], [data-ask-page]").forEach((el) => {
      el.addEventListener("click", (ev) => {
        ev.preventDefault();
        const pid = el.dataset.wikilink || el.dataset.askPage;
        closeCommandPalette();
        if (callbacks.openWikiPage && pid) callbacks.openWikiPage(pid);
      });
    });

    resBox.querySelectorAll("[data-ask-source]").forEach((el) => {
      el.addEventListener("click", () => {
        const sid = el.dataset.askSource;
        closeCommandPalette();
        if (callbacks.switchView) callbacks.switchView("wiki", true);
        if (callbacks.openSourcePreview && sid) callbacks.openSourcePreview(sid);
      });
    });

    document.getElementById("copyAskAnswerBtn")?.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(`# Q: ${data.question}\n\n${data.answer_markdown}\n`);
        showToast("已复制 Graph-RAG 回答 Markdown");
      } catch {
        showToast("复制失败，请手动选中复制");
      }
    });

    document.getElementById("saveAskInboxBtn")?.addEventListener("click", async (ev) => {
      const btn = ev.currentTarget;
      btn.disabled = true;
      btn.textContent = "保存中...";
      try {
        const res = await api("/api/inbox", {
          method: "POST",
          body: JSON.stringify({
            title: `知识问答归档：${data.question.slice(0, 36)}`,
            type: "reflection",
            tags: ["Graph-RAG", "问答沉淀"],
            body: `## 原始提问\n\n${data.question}\n\n## 知识库综合回答\n\n${data.answer_markdown}`,
          }),
        });
        showToast(`已沉淀到 inbox/${res.filename}`);
        if (callbacks.refreshAll) await callbacks.refreshAll();
      } catch (err) {
        showToast(`保存失败：${err.message}`);
      } finally {
        btn.disabled = false;
        btn.textContent = "存入 Inbox";
      }
    });
  } catch (err) {
    resBox.innerHTML = `<p class="muted">检索问答失败：${escHtml(err.message)}</p>`;
  } finally {
    if (submitBtn) {
      submitBtn.disabled = false;
      submitBtn.textContent = "检索作答";
    }
  }
}

async function renderJumpList(query) {
  const listEl = document.getElementById("cmdJumpList");
  if (!listEl) return;

  const quickActions = [
    { kind: "action", id: "act:ask", title: "切换到「问知识库 (Graph-RAG)」", sub: "FTS5 + HippoRAG PPR 多跳综合问答", run: () => switchCmdTab("ask") },
    { kind: "action", id: "act:llms", title: "复制 llms.txt 索引", sub: "一键导出标准 Agent 可读目录", run: () => { closeCommandPalette(); callbacks.copyLlmsTxt?.(); } },
    { kind: "action", id: "act:inbox", title: "新建个人随笔（写入 inbox/）", sub: "自动强脱敏并即时入库", run: () => { closeCommandPalette(); callbacks.openInboxModal?.(); } },
    { kind: "action", id: "act:graph", title: "视图：知识图谱", sub: "双链拓扑与领域集群", run: () => { closeCommandPalette(); callbacks.switchView?.("graph", true); } },
    { kind: "action", id: "act:studio", title: "视图：复盘与博客工坊", sub: "周复盘 / 博客选题池 / PR 避坑清单", run: () => { closeCommandPalette(); callbacks.switchView?.("studio", true); } },
    { kind: "action", id: "act:audit", title: "视图：留痕与健康审计", sub: "脱敏分布 / Wiki Lint 健康分", run: () => { closeCommandPalette(); callbacks.switchView?.("audit", true); } },
  ];

  let items = [];
  let terms = [];
  if (!query) {
    items = [
      ...quickActions,
      ...(state.pages || []).slice(0, 10).map((p) => ({
        kind: "page",
        id: p.page_id,
        title: p.title,
        sub: `${TYPE_LABELS[p.page_type] || p.page_type} · ${p.domain} · ${p.sources_count} 源`,
        run: () => { closeCommandPalette(); callbacks.openWikiPage?.(p.page_id); },
      })),
    ];
  } else {
    const qLow = query.toLowerCase();
    const matchedActions = quickActions.filter(
      (a) => a.title.toLowerCase().includes(qLow) || a.sub.toLowerCase().includes(qLow)
    );
    try {
      const res = await api(`/api/search?q=${encodeURIComponent(query)}&limit=8`);
      terms = res.match_terms || [];
      const wikiItems = (res.wiki_hits || []).map((h) => ({
        kind: "page",
        id: h.page_id,
        title: h.title,
        sub: `[${h.page_type}] ${h.snippet || h.description || ""}`,
        run: () => { closeCommandPalette(); callbacks.openWikiPage?.(h.page_id); },
      }));
      const pprItems = (res.graph_related || []).slice(0, 3).map((g) => ({
        kind: "ppr",
        id: g.page_id,
        title: g.title,
        sub: `[PPR 多跳联想 · ${g.ppr_score}] ${(g.via_titles || []).length ? `经由 ${g.via_titles.join(" / ")} · ` : ""}${g.description || ""}`,
        run: () => { closeCommandPalette(); callbacks.openWikiPage?.(g.page_id); },
      }));
      items = [
        {
          kind: "action",
          id: "act:ask-query",
          title: `问知识库：「${query}」`,
          sub: "用 FTS5 + PPR 多跳检索生成带引用回答",
          run: () => {
            switchCmdTab("ask");
            const askInp = document.getElementById("askWikiInput");
            if (askInp) askInp.value = query;
            runAskWiki(query);
          },
        },
        ...wikiItems,
        ...pprItems,
        ...matchedActions,
      ];
    } catch {
      items = matchedActions;
    }
  }

  jumpItems = items;
  jumpSelectedIdx = 0;

  if (!items.length) {
    listEl.innerHTML = "<div class='cmd-jump-empty'>无匹配结果</div>";
    return;
  }

  listEl.innerHTML = items
    .map(
      (it, idx) => `
      <button type="button" class="cmd-jump-item ${idx === 0 ? "selected" : ""}" data-jump-idx="${idx}">
        <span class="cmd-jump-title">${terms.length && it.kind === "page" ? highlightTermsHtml(it.title, terms) : escHtml(it.title)}</span>
        <span class="cmd-jump-sub">${terms.length && it.kind === "page" ? highlightTermsHtml(it.sub, terms) : escHtml(it.sub)}</span>
      </button>`
    )
    .join("");

  listEl.querySelectorAll("[data-jump-idx]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const idx = Number(btn.dataset.jumpIdx);
      jumpItems[idx]?.run();
    });
  });
}

function updateJumpSelection(delta) {
  if (!jumpItems.length) return;
  jumpSelectedIdx = (jumpSelectedIdx + delta + jumpItems.length) % jumpItems.length;
  const listEl = document.getElementById("cmdJumpList");
  listEl?.querySelectorAll("[data-jump-idx]").forEach((btn, idx) => {
    const sel = idx === jumpSelectedIdx;
    btn.classList.toggle("selected", sel);
    if (sel) btn.scrollIntoView({ block: "nearest" });
  });
}

export function initCommandPalette() {
  const modal = document.getElementById("cmdModal");
  const openBtn = document.getElementById("openCmdPaletteBtn");
  const closeBtn = document.getElementById("closeCmdModalBtn");
  const askForm = document.getElementById("askWikiForm");
  const askInput = document.getElementById("askWikiInput");
  const jumpInput = document.getElementById("cmdJumpInput");

  openBtn?.addEventListener("click", () => openCommandPalette("ask"));
  closeBtn?.addEventListener("click", closeCommandPalette);
  modal?.addEventListener("click", (ev) => {
    if (ev.target === modal) closeCommandPalette();
  });

  document.querySelectorAll("[data-cmd-tab]").forEach((btn) => {
    btn.addEventListener("click", () => switchCmdTab(btn.dataset.cmdTab));
  });

  document.querySelectorAll("[data-ask-sample]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const sample = btn.dataset.askSample;
      if (askInput) askInput.value = sample;
      runAskWiki(sample);
    });
  });

  askForm?.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const q = askInput?.value.trim();
    if (!q) {
      showToast("请输入想问知识库的问题");
      return;
    }
    runAskWiki(q);
  });

  let jumpTimer = null;
  jumpInput?.addEventListener("input", () => {
    clearTimeout(jumpTimer);
    jumpTimer = setTimeout(() => renderJumpList(jumpInput.value.trim()), 120);
  });

  jumpInput?.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowDown") {
      ev.preventDefault();
      updateJumpSelection(1);
    } else if (ev.key === "ArrowUp") {
      ev.preventDefault();
      updateJumpSelection(-1);
    } else if (ev.key === "Enter") {
      ev.preventDefault();
      jumpItems[jumpSelectedIdx]?.run();
    }
  });

  document.addEventListener("keydown", (ev) => {
    if ((ev.metaKey || ev.ctrlKey) && ev.key.toLowerCase() === "k") {
      ev.preventDefault();
      if (modal && !modal.classList.contains("hidden")) {
        closeCommandPalette();
      } else {
        openCommandPalette("ask");
      }
      return;
    }
    if (ev.key === "Escape" && modal && !modal.classList.contains("hidden")) {
      closeCommandPalette();
    }
  });
}
