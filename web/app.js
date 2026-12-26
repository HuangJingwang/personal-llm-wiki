/* Personal OKF / LLM Wiki Workbench — Pure Vanilla JS (Zero Dependencies) */

(function () {
  const state = {
    view: "graph",
    graph: null,
    graphTypeFilter: "all",
    selectedNodeId: null,
    pages: [],
    wikiTypeFilter: "",
    activePage: null,
    studio: null,
    studioTab: "review",
    activeBlogDocId: "pool",
    audit: null,
  };

  const TYPE_COLORS = {
    concept: "var(--concept)",
    pattern: "var(--pattern)",
    decision: "var(--decision)",
  };

  const TYPE_LABELS = {
    concept: "概念 Concept",
    pattern: "模式 Pattern",
    decision: "决策 ADR",
    review: "周复盘",
    draft: "博客草稿",
    checklist: "避坑清单",
  };

  // --- Utilities ---
  async function api(url, options) {
    const resp = await fetch(url, options);
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || `HTTP ${resp.status}`);
    return data;
  }

  function escHtml(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function showToast(msg) {
    const el = document.getElementById("toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(el._timer);
    el._timer = setTimeout(() => el.classList.add("hidden"), 2800);
  }

  // Lightweight safe Markdown -> HTML renderer with clickable [[wikilinks]]
  function renderMarkdown(md) {
    if (!md) return "";
    const lines = md.replace(/\r\n/g, "\n").split("\n");
    const out = [];
    let inCode = false;
    let codeBuf = [];
    let inList = false;
    let listTag = "ul";
    let inTable = false;
    let tableRows = [];

    function flushList() {
      if (inList) {
        out.push(`</${listTag}>`);
        inList = false;
      }
    }

    function flushTable() {
      if (!inTable) return;
      if (tableRows.length >= 2) {
        const headers = tableRows[0];
        const body = tableRows.slice(2);
        let html = "<table><thead><tr>" + headers.map((c) => `<th>${inlineFmt(c)}</th>`).join("") + "</tr></thead><tbody>";
        for (const r of body) {
          html += "<tr>" + r.map((c) => `<td>${inlineFmt(c)}</td>`).join("") + "</tr>";
        }
        html += "</tbody></table>";
        out.push(html);
      }
      inTable = false;
      tableRows = [];
    }

    function inlineFmt(text) {
      let s = escHtml(text);
      // [[page_id|Label]] or [[page_id]]
      s = s.replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, (_, target, label) => {
        const cleanTarget = target.trim();
        const display = (label || cleanTarget).trim();
        return `<a class="wikilink-chip" href="#page=${encodeURIComponent(cleanTarget)}" data-wikilink="${escHtml(cleanTarget)}">${display}</a>`;
      });
      s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
      s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
      s = s.replace(/\*([^*]+)\*/g, "<em>$1</em>");
      return s;
    }

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      if (line.trim().startsWith("```")) {
        flushList();
        flushTable();
        if (!inCode) {
          inCode = true;
          codeBuf = [];
        } else {
          out.push(`<pre><code>${escHtml(codeBuf.join("\n"))}</code></pre>`);
          inCode = false;
        }
        continue;
      }
      if (inCode) {
        codeBuf.push(line);
        continue;
      }

      // Tables
      if (line.trim().startsWith("|") && line.trim().endsWith("|")) {
        flushList();
        const cells = line.trim().slice(1, -1).split("|").map((c) => c.trim());
        inTable = true;
        tableRows.push(cells);
        continue;
      } else {
        flushTable();
      }

      if (!line.trim()) {
        flushList();
        continue;
      }

      const hMatch = line.match(/^(#{1,4})\s+(.+)$/);
      if (hMatch) {
        flushList();
        const lvl = hMatch[1].length;
        out.push(`<h${lvl}>${inlineFmt(hMatch[2])}</h${lvl}>`);
        continue;
      }

      if (line.trim().startsWith("> ")) {
        flushList();
        out.push(`<blockquote>${inlineFmt(line.trim().slice(2))}</blockquote>`);
        continue;
      }

      const ulMatch = line.match(/^\s*[-*]\s+(.+)$/);
      if (ulMatch) {
        if (!inList || listTag !== "ul") {
          flushList();
          inList = true;
          listTag = "ul";
          out.push("<ul>");
        }
        const content = ulMatch[1];
        if (content.startsWith("[ ] ") || content.startsWith("[x] ")) {
          const checked = content.startsWith("[x] ") ? "checked" : "";
          out.push(`<li><input type="checkbox" ${checked} disabled /> ${inlineFmt(content.slice(4))}</li>`);
        } else {
          out.push(`<li>${inlineFmt(content)}</li>`);
        }
        continue;
      }

      const olMatch = line.match(/^\s*\d+\.\s+(.+)$/);
      if (olMatch) {
        if (!inList || listTag !== "ol") {
          flushList();
          inList = true;
          listTag = "ol";
          out.push("<ol>");
        }
        out.push(`<li>${inlineFmt(olMatch[1])}</li>`);
        continue;
      }

      flushList();
      out.push(`<p>${inlineFmt(line)}</p>`);
    }

    flushList();
    flushTable();
    return out.join("\n");
  }

  // --- Theme ---
  function initTheme() {
    const saved = localStorage.getItem("wiki_theme") || "light";
    applyTheme(saved);
    document.getElementById("themeToggle").addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      localStorage.setItem("wiki_theme", next);
      applyTheme(next);
    });
  }

  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    document.getElementById("themeToggle").textContent = theme === "dark" ? "亮色" : "暗色";
  }

  // --- Navigation ---
  function switchView(viewName) {
    state.view = viewName;
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === viewName);
    });
    document.querySelectorAll(".view").forEach((sec) => {
      sec.classList.toggle("active", sec.id === `view-${viewName}`);
    });
    if (viewName === "studio" && !state.studio) loadStudio();
    if (viewName === "audit") loadAudit();
  }

  // --- View 1: Interactive SVG Force/Cluster Graph ---
  function layoutGraphNodes(nodes, edges, width, height) {
    const communities = [...new Set(nodes.map((n) => n.domain))];
    const centers = {};
    const radiusX = width * 0.34;
    const radiusY = height * 0.32;
    communities.forEach((dom, idx) => {
      const angle = (2 * Math.PI * idx) / Math.max(communities.length, 1) - Math.PI / 2;
      centers[dom] = {
        x: width / 2 + radiusX * Math.cos(angle),
        y: height / 2 + radiusY * Math.sin(angle),
      };
    });

    const positioned = nodes.map((n, idx) => {
      const c = centers[n.domain] || { x: width / 2, y: height / 2 };
      const jitterAngle = (idx * 2.39996) % (2 * Math.PI);
      const dist = 36 + (idx % 4) * 24;
      return {
        ...n,
        x: c.x + Math.cos(jitterAngle) * dist,
        y: c.y + Math.sin(jitterAngle) * dist,
        vx: 0,
        vy: 0,
      };
    });

    const byId = Object.fromEntries(positioned.map((n) => [n.id, n]));
    // Deterministic 140-iteration force simulation with collision separation
    for (let iter = 0; iter < 140; iter++) {
      // Repulsion + minimum collision padding
      for (let i = 0; i < positioned.length; i++) {
        for (let j = i + 1; j < positioned.length; j++) {
          const a = positioned[i];
          const b = positioned[j];
          const dx = b.x - a.x || 0.5;
          const dy = b.y - a.y || 0.5;
          const dist2 = dx * dx + dy * dy + 25;
          const dist = Math.sqrt(dist2);
          let force = 6200 / dist2;
          if (dist < 76) {
            force += (76 - dist) * 0.45;
          }
          const fx = (dx / dist) * force;
          const fy = (dy / dist) * force;
          a.vx -= fx;
          a.vy -= fy;
          b.vx += fx;
          b.vy += fy;
        }
      }
      // Edge attraction
      for (const e of edges) {
        const a = byId[e.source];
        const b = byId[e.target];
        if (!a || !b) continue;
        const dx = b.x - a.x;
        const dy = b.y - a.y;
        const dist = Math.sqrt(dx * dx + dy * dy) || 1;
        const targetLen = 148;
        const force = (dist - targetLen) * 0.02 * Math.min(e.weight || 1, 3);
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;
        a.vx += fx;
        a.vy += fy;
        b.vx -= fx;
        b.vy -= fy;
      }
      // Community gravity
      for (const n of positioned) {
        const c = centers[n.domain] || { x: width / 2, y: height / 2 };
        n.vx += (c.x - n.x) * 0.024;
        n.vy += (c.y - n.y) * 0.024;
        n.vx *= 0.72;
        n.vy *= 0.72;
        n.x = Math.max(85, Math.min(width - 85, n.x + n.vx));
        n.y = Math.max(58, Math.min(height - 58, n.y + n.vy));
      }
    }

    // Normalize coordinates to fill the 1120x680 canvas evenly, then resolve label-box collisions
    if (positioned.length > 1) {
      let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
      for (const n of positioned) {
        if (n.x < minX) minX = n.x;
        if (n.x > maxX) maxX = n.x;
        if (n.y < minY) minY = n.y;
        if (n.y > maxY) maxY = n.y;
      }
      const spanX = Math.max(maxX - minX, 1);
      const spanY = Math.max(maxY - minY, 1);
      const padX = 95, padY = 58, padBottom = 68;
      for (const n of positioned) {
        n.x = padX + ((n.x - minX) / spanX) * (width - padX * 2);
        n.y = padY + ((n.y - minY) / spanY) * (height - padY - padBottom);
      }
      for (let pass = 0; pass < 24; pass++) {
        for (let i = 0; i < positioned.length; i++) {
          for (let j = i + 1; j < positioned.length; j++) {
            const a = positioned[i];
            const b = positioned[j];
            const dx = b.x - a.x;
            const dy = b.y - a.y;
            const minDx = 122;
            const minDy = 52;
            if (Math.abs(dx) < minDx && Math.abs(dy) < minDy) {
              const overlapX = (minDx - Math.abs(dx)) * 0.28;
              const overlapY = (minDy - Math.abs(dy)) * 0.42;
              const sx = dx >= 0 ? 1 : -1;
              const sy = dy >= 0 ? 1 : -1;
              if (Math.abs(dx) / minDx > Math.abs(dy) / minDy) {
                a.x -= sx * overlapX;
                b.x += sx * overlapX;
              } else {
                a.y -= sy * overlapY;
                b.y += sy * overlapY;
              }
            }
          }
        }
        for (const n of positioned) {
          n.x = Math.max(padX, Math.min(width - padX, n.x));
          n.y = Math.max(padY, Math.min(height - padBottom, n.y));
        }
      }
    }
    return positioned;
  }

  function renderGraph() {
    if (!state.graph) return;
    const svg = document.getElementById("graphSvg");
    const filter = state.graphTypeFilter;
    const allNodes = state.graph.nodes || [];
    const visibleNodes = filter === "all" ? allNodes : allNodes.filter((n) => n.type === filter);
    const visSet = new Set(visibleNodes.map((n) => n.id));
    const visibleEdges = (state.graph.edges || []).filter((e) => visSet.has(e.source) && visSet.has(e.target));

    const positioned = layoutGraphNodes(visibleNodes, visibleEdges, 1120, 680);
    const posById = Object.fromEntries(positioned.map((n) => [n.id, n]));

    document.getElementById("graphStatsMeta").textContent =
      `${visibleNodes.length} 节点 · ${visibleEdges.length} 双向边 · ${(state.graph.communities || []).length} 领域聚类`;

    const legend = document.getElementById("communityLegend");
    legend.innerHTML = (state.graph.communities || [])
      .map((c) => `<span class="legend-tag">${escHtml(c.label)} (${c.size})</span>`)
      .join("");

    // Neighbor lookup for highlighting
    const neighbors = {};
    visibleEdges.forEach((e) => {
      (neighbors[e.source] = neighbors[e.source] || new Set()).add(e.target);
      (neighbors[e.target] = neighbors[e.target] || new Set()).add(e.source);
    });

    const sel = state.selectedNodeId && visSet.has(state.selectedNodeId) ? state.selectedNodeId : null;
    const selNeighbors = sel ? neighbors[sel] || new Set() : null;

    let html = "<g class='edges'>";
    visibleEdges.forEach((e) => {
      const a = posById[e.source];
      const b = posById[e.target];
      const isHi = sel && (e.source === sel || e.target === sel);
      const cls = sel ? (isHi ? "node-edge highlighted" : "node-edge dimmed") : "node-edge";
      const sw = Math.min(1 + (e.weight || 1) * 0.6, 3.2);
      html += `<line class="${cls}" x1="${a.x.toFixed(1)}" y1="${a.y.toFixed(1)}" x2="${b.x.toFixed(1)}" y2="${b.y.toFixed(1)}" stroke-width="${sw}" />`;
    });
    html += "</g><g class='nodes'>";

    positioned.forEach((n) => {
      const r = Math.min(9 + Math.sqrt((n.sources_count || 1) * 3) + (n.degree || 0) * 0.5, 22);
      const color = TYPE_COLORS[n.type] || "var(--accent)";
      const isDim = sel && n.id !== sel && !selNeighbors.has(n.id);
      const shortTitle = n.title.length > 11 ? n.title.slice(0, 10) + "…" : n.title;
      const stroke = n.id === sel ? "var(--text)" : "var(--bg-elev)";
      html += `
        <g class="graph-node ${isDim ? "dimmed" : ""}" data-node-id="${escHtml(n.id)}" transform="translate(${n.x.toFixed(1)},${n.y.toFixed(1)})">
          <title>${escHtml(n.title)} (${escHtml(TYPE_LABELS[n.type] || n.type)} · ${n.sources_count || 0} 源)</title>
          <circle r="${r.toFixed(1)}" fill="${color}" stroke="${stroke}" stroke-width="${n.id === sel ? 3 : 2}" />
          <text y="${(r + 14).toFixed(1)}" text-anchor="middle" style="pointer-events:none;user-select:none;paint-order:stroke;stroke:var(--bg-elev);stroke-width:4px;stroke-linejoin:round;">${escHtml(shortTitle)}</text>
        </g>`;
    });
    html += "</g>";
    svg.innerHTML = html;

    svg.querySelectorAll(".graph-node").forEach((g) => {
      g.addEventListener("click", (ev) => {
        ev.stopPropagation();
        const id = g.dataset.nodeId;
        state.selectedNodeId = state.selectedNodeId === id ? null : id;
        renderGraph();
        if (state.selectedNodeId) inspectGraphNode(state.selectedNodeId);
      });
    });

    svg.onclick = () => {
      if (state.selectedNodeId) {
        state.selectedNodeId = null;
        renderGraph();
      }
    };
  }

  async function inspectGraphNode(pageId) {
    const box = document.getElementById("graphInspector");
    box.innerHTML = "<p class='muted'>加载节点详情...</p>";
    try {
      const p = await api(`/api/page?id=${encodeURIComponent(pageId)}`);
      const related = [...(p.outgoing || []), ...(p.backlinks || [])];
      const uniqRel = [];
      const seen = new Set();
      for (const r of related) {
        const rid = r.target_page_id || r.source_page_id;
        if (rid && !seen.has(rid)) {
          seen.add(rid);
          uniqRel.push({ id: rid, title: r.title || rid });
        }
      }
      box.innerHTML = `
        <div class="badge" style="margin-bottom:8px">${escHtml(TYPE_LABELS[p.page_type] || p.page_type)} · ${escHtml(p.domain)}</div>
        <h3 style="margin:4px 0 8px;font-family:var(--font-serif)">${escHtml(p.title)}</h3>
        <p style="font-size:13px;color:var(--text-muted);margin-top:0">${escHtml(p.description)}</p>
        <div class="meta-kv"><span>信任等级</span><strong>${escHtml(p.confidence)}</strong></div>
        <div class="meta-kv"><span>支撑来源</span><strong>${p.sources_count} 份</strong></div>
        <div class="meta-kv"><span>最近活跃</span><strong>${escHtml(p.updated_at)}</strong></div>
        <div style="margin:14px 0">
          <button class="btn btn-primary" style="width:100%" id="openInReaderBtn">在 Wiki 阅读器中打开</button>
        </div>
        <h4 style="font-size:12px;color:var(--text-muted);margin:14px 0 8px">相邻节点 (${uniqRel.length})</h4>
        <div>
          ${uniqRel
            .slice(0, 8)
            .map(
              (r) =>
                `<button class="meta-link-btn" data-jump-node="${escHtml(r.id)}">${escHtml(r.title)}</button>`
            )
            .join("") || "<p class='muted'>暂无关联节点</p>"}
        </div>
      `;
      document.getElementById("openInReaderBtn").addEventListener("click", () => {
        switchView("wiki");
        openWikiPage(p.page_id);
      });
      box.querySelectorAll("[data-jump-node]").forEach((btn) => {
        btn.addEventListener("click", () => {
          state.selectedNodeId = btn.dataset.jumpNode;
          renderGraph();
          inspectGraphNode(state.selectedNodeId);
        });
      });
    } catch (err) {
      box.innerHTML = `<p class="muted">加载失败：${escHtml(err.message)}</p>`;
    }
  }

  // --- View 2: Wiki Reader & FTS5 Search ---
  function renderPageList() {
    const container = document.getElementById("wikiPageList");
    const filtered = state.wikiTypeFilter
      ? state.pages.filter((p) => p.page_type === state.wikiTypeFilter)
      : state.pages;
    container.innerHTML = filtered
      .map(
        (p) => `
      <div class="page-item ${state.activePage && state.activePage.page_id === p.page_id ? "active" : ""}" data-page-id="${escHtml(p.page_id)}">
        <div class="page-item-title">${escHtml(p.title)}</div>
        <div class="page-item-sub">${escHtml(p.page_type)} · ${escHtml(p.domain)} · ${p.sources_count} 源</div>
      </div>`
      )
      .join("");

    container.querySelectorAll(".page-item").forEach((el) => {
      el.addEventListener("click", () => openWikiPage(el.dataset.pageId));
    });
  }

  async function openWikiPage(pageId) {
    try {
      const p = await api(`/api/page?id=${encodeURIComponent(pageId)}`);
      state.activePage = p;
      renderPageList();

      const reader = document.getElementById("wikiReader");
      reader.innerHTML = `<div class="md-body">${renderMarkdown(p.body_no_frontmatter || p.body_markdown)}</div>`;
      reader.querySelectorAll("[data-wikilink]").forEach((a) => {
        a.addEventListener("click", (ev) => {
          ev.preventDefault();
          openWikiPage(a.dataset.wikilink);
        });
      });

      document.getElementById("okfTrustSignals").innerHTML = `
        <div class="meta-kv"><span>类型</span><strong>${escHtml(TYPE_LABELS[p.page_type] || p.page_type)}</strong></div>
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
            <div><strong>${escHtml(pr.title)}</strong></div>
            <div class="prov-id">${escHtml(pr.source_id)} · ${escHtml(pr.date || "")}</div>
          </div>`
          )
          .join("");
      } else {
        provBox.innerHTML = "<span class='meta-empty'>暂无来源</span>";
      }
    } catch (err) {
      showToast(`打开页面失败: ${err.message}`);
    }
  }

  function initFtsSearch() {
    const input = document.getElementById("ftsInput");
    const panel = document.getElementById("searchResultsPanel");
    const lat = document.getElementById("searchLatency");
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
          lat.textContent = `FTS5 命中 ${res.wiki_hits.length} 篇 Wiki / ${res.source_hits.length} 份源 · ${ms} ms`;
          panel.classList.remove("hidden");
          if (!res.wiki_hits.length && !res.source_hits.length) {
            panel.innerHTML = "<div class='search-hit'>无匹配结果</div>";
            return;
          }
          panel.innerHTML = res.wiki_hits
            .map(
              (h) => `
            <div class="search-hit" data-hit-id="${escHtml(h.page_id)}">
              <div class="search-hit-title">[${escHtml(h.page_type)}] ${escHtml(h.title)}</div>
              <div class="search-hit-snippet">${escHtml(h.snippet || h.description || "")}</div>
            </div>`
            )
            .join("");
          panel.querySelectorAll("[data-hit-id]").forEach((el) => {
            el.addEventListener("click", () => {
              openWikiPage(el.dataset.hitId);
              panel.classList.add("hidden");
            });
          });
        } catch (err) {
          lat.textContent = `检索出错: ${err.message}`;
        }
      }, 150);
    });

    document.addEventListener("keydown", (ev) => {
      if (ev.key === "/" && document.activeElement.tagName !== "INPUT") {
        ev.preventDefault();
        switchView("wiki");
        input.focus();
      }
    });
  }

  // --- View 3: Review & Blog Studio ---
  async function loadStudio() {
    try {
      state.studio = await api("/api/studio");
      renderStudio();
    } catch (err) {
      document.getElementById("studioContent").innerHTML = `<p class="muted">加载失败：${escHtml(err.message)}</p>`;
    }
  }

  function currentStudioMarkdown() {
    if (!state.studio) return "";
    if (state.studioTab === "review") {
      return state.studio.latest_review ? state.studio.latest_review.body_markdown : "";
    }
    if (state.studioTab === "blog") {
      if (state.activeBlogDocId === "pool") {
        return state.studio.topic_pool ? state.studio.topic_pool.body_markdown : "";
      }
      const found = (state.studio.outlines || []).find((o) => o.page_id === state.activeBlogDocId);
      return found ? found.body_markdown : "";
    }
    if (state.studioTab === "pitfalls") {
      const first = (state.studio.checklists || [])[0];
      return first ? first.body_markdown : "";
    }
    return "";
  }

  function renderStudio() {
    const box = document.getElementById("studioContent");
    if (!state.studio) return;

    if (state.studioTab === "review") {
      const rev = state.studio.latest_review;
      if (!rev) {
        box.innerHTML = "<p class='muted'>尚未生成周度复盘，点击上方「重新生成当前工坊」即可生成。</p>";
        return;
      }
      const raw = rev.body_no_frontmatter || rev.body_markdown;
      const quoteMatch = raw.match(/## 300 字个人感悟\s*\n+> ([^\n]+)/);
      const spotlight = quoteMatch
        ? `<div class="reflection-spotlight"><strong>300 字个人感悟</strong><br/>${escHtml(quoteMatch[1])}</div>`
        : "";
      box.innerHTML = `${spotlight}<div class="md-body">${renderMarkdown(raw)}</div>`;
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
      const doc =
        state.activeBlogDocId === "pool"
          ? pool
          : outlines.find((o) => o.page_id === state.activeBlogDocId) || pool;
      box.innerHTML =
        switcher +
        (doc
          ? `<div class="md-body">${renderMarkdown(doc.body_no_frontmatter || doc.body_markdown)}</div>`
          : "<p class='muted'>暂无博客选题草稿。</p>");
      box.querySelectorAll("[data-bdoc]").forEach((btn) => {
        btn.addEventListener("click", () => {
          state.activeBlogDocId = btn.dataset.bdoc;
          renderStudio();
        });
      });
    } else if (state.studioTab === "pitfalls") {
      const chk = (state.studio.checklists || [])[0];
      if (!chk) {
        box.innerHTML = "<p class='muted'>暂无避坑自查清单。</p>";
        return;
      }
      renderInteractiveChecklist(box, chk);
    }

    // Make [[wikilinks]] inside studio jump into Wiki Reader
    box.querySelectorAll("[data-wikilink]").forEach((a) => {
      a.addEventListener("click", (ev) => {
        ev.preventDefault();
        switchView("wiki");
        openWikiPage(a.dataset.wikilink);
      });
    });
  }

  function renderInteractiveChecklist(container, doc) {
    const raw = doc.body_no_frontmatter || doc.body_markdown;
    const savedKey = `wiki_chk_${doc.slug}`;
    const savedState = JSON.parse(localStorage.getItem(savedKey) || "{}");
    const lines = raw.split("\n");
    let itemIdx = 0;
    const sectionsHtml = [];

    for (const line of lines) {
      if (line.startsWith("# ")) {
        sectionsHtml.push(`<h1 style="font-family:var(--font-serif);margin-top:0">${escHtml(line.slice(2))}</h1>`);
      } else if (line.startsWith("## ")) {
        sectionsHtml.push(`<h2 style="font-family:var(--font-serif);margin-top:22px">${escHtml(line.slice(3))}</h2>`);
      } else if (line.startsWith("- [ ] ")) {
        const idx = itemIdx++;
        const done = Boolean(savedState[idx]);
        const txt = line.slice(6);
        sectionsHtml.push(`
          <div class="chk-row ${done ? "done" : ""}" data-chk-idx="${idx}">
            <input type="checkbox" id="chk_${idx}" ${done ? "checked" : ""} />
            <label for="chk_${idx}">${renderMarkdown(txt).replace(/^<p>|<\/p>$/g, "")}</label>
          </div>`);
      }
    }

    const total = itemIdx;
    const checkedCount = Object.values(savedState).filter(Boolean).length;
    const pct = total ? Math.round((checkedCount / total) * 100) : 0;

    container.innerHTML = `
      <div class="checklist-progress">
        <strong>PR 自查进度：${checkedCount} / ${total} (${pct}%)</strong>
        <div class="progress-track"><div class="progress-fill" style="width:${pct}%"></div></div>
        <button class="btn btn-ghost" id="resetChkBtn">重置勾选</button>
      </div>
      <div class="md-body">${sectionsHtml.join("")}</div>`;

    container.querySelectorAll(".chk-row input[type='checkbox']").forEach((cb) => {
      cb.addEventListener("change", () => {
        const row = cb.closest(".chk-row");
        const idx = row.dataset.chkIdx;
        savedState[idx] = cb.checked;
        localStorage.setItem(savedKey, JSON.stringify(savedState));
        renderInteractiveChecklist(container, doc);
      });
    });

    document.getElementById("resetChkBtn").addEventListener("click", () => {
      localStorage.removeItem(savedKey);
      renderInteractiveChecklist(container, doc);
    });
  }

  // --- View 4: Audit & Lint ---
  async function loadAudit() {
    try {
      state.audit = await api("/api/audit");
      renderAudit();
    } catch (err) {
      showToast(`审计数据加载失败: ${err.message}`);
    }
  }

  function renderAudit() {
    if (!state.audit) return;
    const { stats, lint, runs } = state.audit;

    document.getElementById("auditKpis").innerHTML = `
      <div class="kpi-card">
        <div class="kpi-label">入库来源（增量哈希）</div>
        <div class="kpi-value">${stats.sources_total}</div>
        <div class="kpi-sub">${Object.entries(stats.sources_by_ingestor || {}).map(([k, v]) => `${k}: ${v}`).join(" · ")}</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">脱敏清洗拦截</div>
        <div class="kpi-value">${stats.total_sanitized_redactions}</div>
        <div class="kpi-sub">内网域名 / Token / 路径 / 私有代号</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">编译知识卡片</div>
        <div class="kpi-value">${stats.pages_total}</div>
        <div class="kpi-sub">${stats.links_total} 条双向关联边</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Wiki Lint 健康评分</div>
        <div class="kpi-value">${lint.health_score}<span style="font-size:16px;color:var(--text-muted)">/100</span></div>
        <div class="kpi-sub">断链 ${lint.summary.broken_links} · 孤岛 ${lint.summary.orphan_pages} · 泄露 ${lint.summary.sanitization_leaks}</div>
      </div>
    `;

    const leakBadge = document.getElementById("leakZeroBadge");
    leakBadge.textContent = `泄露复核：${lint.summary.sanitization_leaks}`;
    leakBadge.className = `badge ${lint.summary.sanitization_leaks === 0 ? "badge-ok" : "badge-danger"}`;

    const redMap = stats.redactions_by_category || {};
    const maxRed = Math.max(1, ...Object.values(redMap));
    const redEntries = Object.entries(redMap).sort((a, b) => b[1] - a[1]);
    document.getElementById("redactionChart").innerHTML = redEntries.length
      ? redEntries
          .map(
            ([cat, count]) => `
        <div class="bar-row">
          <div class="bar-row-top"><span><code>${escHtml(cat)}</code></span><strong>${count} 处</strong></div>
          <div class="bar-track"><div class="bar-fill" style="width:${Math.max(4, (count / maxRed) * 100)}%"></div></div>
        </div>`
          )
          .join("")
      : "<p class='muted'>暂无脱敏拦截记录。</p>";

    document.getElementById("lintScoreBadge").textContent = `${lint.health_score} / 100`;
    const issBox = document.getElementById("lintIssuesList");
    issBox.innerHTML = lint.issues.length
      ? lint.issues
          .map(
            (i) => `
        <div class="issue-item ${escHtml(i.severity)}">
          <strong>[${escHtml(i.severity.toUpperCase())}] ${escHtml(i.code)}</strong>${i.page_id ? ` <code>${escHtml(i.page_id)}</code>` : ""} — ${escHtml(i.message)}
        </div>`
          )
          .join("")
      : "<div class='issue-item info'>全部巡检通过，无异常。</div>";

    document.getElementById("runCountLabel").textContent = `最近 ${runs.length} 次执行记录`;
    document.getElementById("auditRunsTbody").innerHTML = runs
      .map(
        (r) => `
      <tr>
        <td><code>#${r.run_id}</code></td>
        <td><strong>${escHtml(r.action)}</strong></td>
        <td><code>${escHtml(r.mode)}</code></td>
        <td>+${r.ingested_count} / ~${r.updated_count} / =${r.skipped_count}</td>
        <td>${r.total_redactions}</td>
        <td><code>${escHtml(r.finished_at)}</code></td>
      </tr>`
      )
      .join("");
  }

  // --- Global Actions & Bootstrap ---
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
    renderGraph();
    renderPageList();
    if (!state.activePage && state.pages.length) {
      openWikiPage(state.pages[0].page_id);
    }
    if (state.view === "studio") await loadStudio();
    if (state.view === "audit") await loadAudit();
  }

  function wireEvents() {
    document.querySelectorAll(".nav-tab").forEach((btn) => {
      btn.addEventListener("click", () => switchView(btn.dataset.view));
    });

    document.querySelectorAll("#graphTypeFilters .chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        document.querySelectorAll("#graphTypeFilters .chip").forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        state.graphTypeFilter = chip.dataset.type;
        renderGraph();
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
        renderStudio();
      });
    });

    document.getElementById("distillBtn").addEventListener("click", async (ev) => {
      const btn = ev.currentTarget;
      btn.disabled = true;
      btn.textContent = "蒸馏中...";
      try {
        const res = await api("/api/actions/distill", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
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

    document.getElementById("regenStudioBtn").addEventListener("click", async (ev) => {
      const btn = ev.currentTarget;
      const targetMap = { review: "review", blog: "blog-ideas", pitfalls: "pitfalls" };
      btn.disabled = true;
      try {
        await api("/api/actions/generate", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ target: targetMap[state.studioTab] || "review" }),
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

    document.getElementById("copyStudioBtn").addEventListener("click", async () => {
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
  }

  initTheme();
  wireEvents();
  initFtsSearch();
  refreshAll().catch((err) => showToast(`初始化失败：${err.message}`));
})();
