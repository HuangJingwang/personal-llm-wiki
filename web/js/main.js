/* Workbench Main Entrypoint — Native ES Modules + Hash Routing + Quick Inbox Modal */

import { api, showToast } from "./api.js";
import { configureGraphCallbacks, inspectGraphNode, renderGraph, updateGraphHighlight } from "./graph.js";
import { state } from "./state.js";
import { configureAuditCallbacks, loadAudit } from "./views/audit.js";
import { configureStudioCallbacks, currentStudioMarkdown, loadStudio, renderStudio } from "./views/studio.js";
import { configureWikiCallbacks, initFtsSearch, openWikiPage, renderPageList } from "./views/wiki.js";

function setHashQuietly(hashValue) {
  const target = `#${hashValue}`;
  if (window.location.hash !== target) {
    window.history.pushState(null, "", target);
  }
}

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  const btn = document.getElementById("themeToggle");
  if (btn) btn.textContent = theme === "dark" ? "亮色" : "暗色";
}

function initTheme() {
  const saved = localStorage.getItem("wiki_theme") || "light";
  applyTheme(saved);
  document.getElementById("themeToggle")?.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    localStorage.setItem("wiki_theme", next);
    applyTheme(next);
  });
}

function switchView(viewName, updateHash = true) {
  const valid = ["graph", "wiki", "studio", "audit"];
  const next = valid.includes(viewName) ? viewName : "graph";
  state.view = next;

  document.querySelectorAll(".nav-tab").forEach((btn) => {
    const isAct = btn.dataset.view === next;
    btn.classList.toggle("active", isAct);
    btn.setAttribute("aria-selected", isAct ? "true" : "false");
  });
  document.querySelectorAll(".view").forEach((sec) => {
    sec.classList.toggle("active", sec.id === `view-${next}`);
  });

  if (updateHash) {
    if (next === "studio") {
      setHashQuietly(`studio/${state.studioTab}`);
    } else if (next === "wiki" && state.activePage) {
      setHashQuietly(`wiki/page=${encodeURIComponent(state.activePage.page_id)}`);
    } else {
      setHashQuietly(next);
    }
  }

  if (next === "studio" && !state.studio) loadStudio();
  if (next === "audit") loadAudit();
}

function navigateToWikiPage(pageId) {
  switchView("wiki", false);
  openWikiPage(pageId, true);
}

function applyLocationHash() {
  const raw = window.location.hash.replace(/^#/, "").trim();
  if (!raw) {
    switchView("graph", false);
    return;
  }
  if (raw.startsWith("wiki")) {
    switchView("wiki", false);
    const m = raw.match(/page=([^&]+)/);
    if (m) {
      openWikiPage(decodeURIComponent(m[1]), false);
    }
    return;
  }
  if (raw.startsWith("page=")) {
    switchView("wiki", false);
    openWikiPage(decodeURIComponent(raw.slice(5)), false);
    return;
  }
  if (raw.startsWith("studio")) {
    const sub = raw.split("/")[1];
    if (["review", "blog", "pitfalls"].includes(sub)) {
      state.studioTab = sub;
      document.querySelectorAll("#studioSubtabs .chip").forEach((c) => {
        c.classList.toggle("active", c.dataset.studio === sub);
      });
    }
    switchView("studio", false);
    if (state.studio) renderStudio();
    return;
  }
  if (raw.startsWith("audit")) {
    switchView("audit", false);
    return;
  }
  if (raw.startsWith("graph")) {
    switchView("graph", false);
    const m = raw.match(/node=([^&]+)/);
    if (m) {
      state.selectedNodeId = decodeURIComponent(m[1]);
      updateGraphHighlight();
      inspectGraphNode(state.selectedNodeId);
    }
    return;
  }
  switchView("graph", false);
}

async function refreshAll() {
  const [stats, graph, pagesRes] = await Promise.all([
    api("/api/stats"),
    api("/api/graph"),
    api("/api/pages"),
  ]);
  document.getElementById("wikiTitle").textContent = stats.wiki_title || "Personal OKF / LLM Wiki";
  document.getElementById("healthPill").textContent = `健康 ${stats.health_score}/100`;
  state.graph = graph;
  state.pages = pagesRes.pages || [];
  renderGraph(true);
  renderPageList();
  if (!state.activePage && state.pages.length) {
    openWikiPage(state.pages[0].page_id, false);
  }
  if (state.view === "studio") await loadStudio();
  if (state.view === "audit") await loadAudit();
}

function wireInboxModal() {
  const modal = document.getElementById("inboxModal");
  const form = document.getElementById("inboxForm");
  const openModal = () => {
    modal?.classList.remove("hidden");
    document.getElementById("inboxTitleInput")?.focus();
  };
  const closeModal = () => {
    modal?.classList.add("hidden");
  };

  document.getElementById("newInboxBtn")?.addEventListener("click", openModal);
  document.getElementById("closeInboxModalBtn")?.addEventListener("click", closeModal);
  document.getElementById("cancelInboxBtn")?.addEventListener("click", closeModal);
  modal?.addEventListener("click", (ev) => {
    if (ev.target === modal) closeModal();
  });
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && modal && !modal.classList.contains("hidden")) {
      closeModal();
    }
  });

  form?.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const saveBtn = document.getElementById("saveInboxBtn");
    const title = document.getElementById("inboxTitleInput").value.trim();
    const domain = document.getElementById("inboxDomainSelect").value.trim();
    const tags = document.getElementById("inboxTagsInput").value.trim();
    const body = document.getElementById("inboxBodyInput").value.trim();
    if (!title || !body) {
      showToast("请填写标题和正文");
      return;
    }
    saveBtn.disabled = true;
    saveBtn.textContent = "保存中...";
    try {
      const res = await api("/api/inbox", {
        method: "POST",
        body: JSON.stringify({ title, domain: domain || null, tags, body }),
      });
      form.reset();
      closeModal();
      showToast(`已保存并入库：inbox/${res.filename}（点击「一键蒸馏」可立即参与编译）`);
      await refreshAll();
    } catch (err) {
      showToast(`保存随笔失败：${err.message}`);
    } finally {
      saveBtn.disabled = false;
      saveBtn.textContent = "保存并立即入库";
    }
  });
}

function wireEvents() {
  document.querySelectorAll(".nav-tab").forEach((btn) => {
    btn.addEventListener("click", () => switchView(btn.dataset.view, true));
  });

  document.querySelectorAll("#graphTypeFilters .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll("#graphTypeFilters .chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      state.graphTypeFilter = chip.dataset.type;
      renderGraph(true);
    });
  });

  document.querySelectorAll("#wikiTypePills .mini-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      document.querySelectorAll("#wikiTypePills .mini-pill").forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      state.wikiTypeFilter = pill.dataset.type;
      renderPageList();
    });
  });

  document.querySelectorAll("#studioSubtabs .chip").forEach((chip) => {
    chip.addEventListener("click", () => {
      document.querySelectorAll("#studioSubtabs .chip").forEach((c) => c.classList.remove("active"));
      chip.classList.add("active");
      state.studioTab = chip.dataset.studio;
      setHashQuietly(`studio/${state.studioTab}`);
      renderStudio();
    });
  });

  document.getElementById("distillBtn")?.addEventListener("click", async (ev) => {
    const btn = ev.currentTarget;
    btn.disabled = true;
    btn.textContent = "蒸馏中...";
    try {
      const res = await api("/api/actions/distill", {
        method: "POST",
        body: JSON.stringify({ mode: "local", days: 7 }),
      });
      await refreshAll();
      await loadStudio();
      await loadAudit();
      showToast(
        `蒸馏完成：${res.compile.concepts} 概念 / ${res.compile.patterns} 模式 / 健康分 ${res.health_score}`
      );
    } catch (err) {
      showToast(`蒸馏失败：${err.message}`);
    } finally {
      btn.disabled = false;
      btn.textContent = "一键蒸馏";
    }
  });

  document.getElementById("regenStudioBtn")?.addEventListener("click", async (ev) => {
    const btn = ev.currentTarget;
    const targetMap = { review: "review", blog: "blog-ideas", pitfalls: "pitfalls" };
    const payload = { target: targetMap[state.studioTab] || "review" };
    if (state.studioTab === "pitfalls") {
      payload.domain = state.activeChecklistDomain || "all";
    }
    btn.disabled = true;
    try {
      await api("/api/actions/generate", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      await loadStudio();
      await refreshAll();
      showToast("已重新生成最新内容");
    } catch (err) {
      showToast(`生成失败：${err.message}`);
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById("copyStudioBtn")?.addEventListener("click", async () => {
    const md = currentStudioMarkdown();
    if (!md) {
      showToast("当前没有可复制的 Markdown 内容");
      return;
    }
    try {
      await navigator.clipboard.writeText(md);
      showToast("已复制完整 Markdown 到剪贴板");
    } catch {
      showToast("浏览器拒绝剪贴板权限，请手动全选复制");
    }
  });

  window.addEventListener("hashchange", applyLocationHash);
  wireInboxModal();
}

// Configure inter-module callbacks
configureGraphCallbacks({
  openWikiCallback: navigateToWikiPage,
  nodeSelectCallback: (nodeId) => {
    if (nodeId) setHashQuietly(`graph/node=${encodeURIComponent(nodeId)}`);
    else setHashQuietly("graph");
  },
});
configureWikiCallbacks({
  hashSync: setHashQuietly,
  switchToWiki: () => switchView("wiki", true),
  dataMutated: refreshAll,
});
configureStudioCallbacks({
  openWikiCallback: navigateToWikiPage,
  refreshGlobalCallback: refreshAll,
});
configureAuditCallbacks({
  openWikiCallback: navigateToWikiPage,
});

initTheme();
wireEvents();
initFtsSearch();
refreshAll()
  .then(() => applyLocationHash())
  .catch((err) => showToast(`初始化失败：${err.message}`));
