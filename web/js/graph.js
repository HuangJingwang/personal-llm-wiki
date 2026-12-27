/* Interactive SVG Knowledge Graph
 *
 * Key upgrades:
 * - Decouples physics layout computation from click highlighting (zero layout jump on click)
 * - Real SVG `viewBox` cursor-centered wheel zoom + pointer drag panning + reset view controls
 * - Legend rendered outside the canvas (zero node occlusion)
 * - Strips redundant "ADR：" prefix from node labels
 * - Retains 1-hop ghosted neighbor nodes when filtering by type
 */

import { api, escHtml } from "./api.js";
import { state, TYPE_COLORS, TYPE_LABELS } from "./state.js";

const BASE_W = 1120;
const BASE_H = 680;
const MIN_ZOOM = 0.45;
const MAX_ZOOM = 3.2;

let cachedLayoutKey = "";
let cachedPositioned = [];
let cachedPosById = {};
let cachedVisibleEdges = [];
let cachedPrimaryIds = new Set();
let cachedNeighbors = {};
let viewBox = { x: 0, y: 0, w: BASE_W, h: BASE_H };
let interactionsWired = false;
let onNavigateToWiki = null;
let onNodeHashUpdate = null;

export function configureGraphCallbacks({ openWikiCallback, nodeSelectCallback }) {
  onNavigateToWiki = openWikiCallback;
  onNodeHashUpdate = nodeSelectCallback;
}

function stripAdrPrefix(title) {
  return String(title || "").replace(/^ADR\s*[:：]\s*/i, "").trim();
}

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
  for (let iter = 0; iter < 140; iter++) {
    for (let i = 0; i < positioned.length; i++) {
      for (let j = i + 1; j < positioned.length; j++) {
        const a = positioned[i];
        const b = positioned[j];
        const dx = b.x - a.x || 0.5;
        const dy = b.y - a.y || 0.5;
        const dist2 = dx * dx + dy * dy + 25;
        const dist = Math.sqrt(dist2);
        let force = 6200 / dist2;
        if (dist < 78) force += (78 - dist) * 0.45;
        const fx = (dx / dist) * force;
        const fy = (dy / dist) * force;
        a.vx -= fx;
        a.vy -= fy;
        b.vx += fx;
        b.vy += fy;
      }
    }
    for (const e of edges) {
      const a = byId[e.source];
      const b = byId[e.target];
      if (!a || !b) continue;
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const dist = Math.sqrt(dx * dx + dy * dy) || 1;
      const force = (dist - 150) * 0.02 * Math.min(e.weight || 1, 3);
      const fx = (dx / dist) * force;
      const fy = (dy / dist) * force;
      a.vx += fx;
      a.vy += fy;
      b.vx -= fx;
      b.vy -= fy;
    }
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
    const padX = 95, padY = 52, padBottom = 46;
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
          const minDx = 126;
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

function applyViewBox() {
  const svg = document.getElementById("graphSvg");
  if (!svg) return;
  svg.setAttribute(
    "viewBox",
    `${viewBox.x.toFixed(1)} ${viewBox.y.toFixed(1)} ${viewBox.w.toFixed(1)} ${viewBox.h.toFixed(1)}`
  );
  const zoomPct = Math.round((BASE_W / viewBox.w) * 100);
  const label = document.getElementById("graphZoomLabel");
  if (label) label.textContent = `${zoomPct}%`;
}

export function resetGraphView() {
  viewBox = { x: 0, y: 0, w: BASE_W, h: BASE_H };
  applyViewBox();
}

function zoomAt(factor, centerX = viewBox.x + viewBox.w / 2, centerY = viewBox.y + viewBox.h / 2) {
  const curZoom = BASE_W / viewBox.w;
  const nextZoom = Math.max(MIN_ZOOM, Math.min(MAX_ZOOM, curZoom * factor));
  const nextW = BASE_W / nextZoom;
  const nextH = BASE_H / nextZoom;
  const rx = (centerX - viewBox.x) / viewBox.w;
  const ry = (centerY - viewBox.y) / viewBox.h;
  viewBox = {
    x: centerX - rx * nextW,
    y: centerY - ry * nextH,
    w: nextW,
    h: nextH,
  };
  applyViewBox();
}

function wireGraphPanZoom() {
  if (interactionsWired) return;
  const svg = document.getElementById("graphSvg");
  if (!svg) return;
  interactionsWired = true;

  let isDragging = false;
  let didDrag = false;
  let startClient = { x: 0, y: 0 };
  let startVB = { x: 0, y: 0 };

  svg.addEventListener(
    "wheel",
    (ev) => {
      ev.preventDefault();
      const rect = svg.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const mx = viewBox.x + ((ev.clientX - rect.left) / rect.width) * viewBox.w;
      const my = viewBox.y + ((ev.clientY - rect.top) / rect.height) * viewBox.h;
      const factor = ev.deltaY < 0 ? 1.14 : 0.88;
      zoomAt(factor, mx, my);
    },
    { passive: false }
  );

  svg.addEventListener("pointerdown", (ev) => {
    if (ev.button !== 0) return;
    if (ev.target.closest(".graph-node")) return;
    isDragging = true;
    didDrag = false;
    startClient = { x: ev.clientX, y: ev.clientY };
    startVB = { x: viewBox.x, y: viewBox.y };
    svg.classList.add("panning");
    svg.setPointerCapture(ev.pointerId);
  });

  svg.addEventListener("pointermove", (ev) => {
    if (!isDragging) return;
    const rect = svg.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const dxPx = ev.clientX - startClient.x;
    const dyPx = ev.clientY - startClient.y;
    if (Math.abs(dxPx) > 3 || Math.abs(dyPx) > 3) didDrag = true;
    viewBox.x = startVB.x - (dxPx / rect.width) * viewBox.w;
    viewBox.y = startVB.y - (dyPx / rect.height) * viewBox.h;
    applyViewBox();
  });

  const endDrag = () => {
    if (!isDragging) return;
    isDragging = false;
    svg.classList.remove("panning");
  };
  svg.addEventListener("pointerup", endDrag);
  svg.addEventListener("pointercancel", endDrag);

  svg.addEventListener("click", (ev) => {
    if (didDrag) {
      didDrag = false;
      return;
    }
    if (!ev.target.closest(".graph-node") && state.selectedNodeId) {
      state.selectedNodeId = null;
      updateGraphHighlight();
      if (onNodeHashUpdate) onNodeHashUpdate(null);
    }
  });

  document.getElementById("graphZoomInBtn")?.addEventListener("click", () => zoomAt(1.22));
  document.getElementById("graphZoomOutBtn")?.addEventListener("click", () => zoomAt(0.82));
  document.getElementById("graphResetViewBtn")?.addEventListener("click", resetGraphView);
}

/**
 * Update ONLY visual selection & 1-hop highlight classes without recomputing layout!
 */
export function updateGraphHighlight() {
  const svg = document.getElementById("graphSvg");
  if (!svg) return;
  const sel = state.selectedNodeId && cachedPosById[state.selectedNodeId] ? state.selectedNodeId : null;
  const selNeighbors = sel ? cachedNeighbors[sel] || new Set() : null;
  const isFiltered = state.graphTypeFilter !== "all";

  svg.querySelectorAll(".node-edge").forEach((line) => {
    const s = line.dataset.source;
    const t = line.dataset.target;
    const isGhost = isFiltered && (!cachedPrimaryIds.has(s) || !cachedPrimaryIds.has(t));
    line.classList.remove("highlighted", "dimmed", "ghost-edge");
    if (sel) {
      if (s === sel || t === sel) {
        line.classList.add("highlighted");
      } else {
        line.classList.add("dimmed");
      }
    } else if (isGhost) {
      line.classList.add("ghost-edge");
    }
  });

  svg.querySelectorAll(".graph-node").forEach((g) => {
    const id = g.dataset.nodeId;
    const isPrimary = cachedPrimaryIds.has(id);
    g.classList.remove("dimmed", "neighbor-ghost");
    const circle = g.querySelector("circle");
    if (sel) {
      if (id !== sel && !selNeighbors.has(id)) {
        g.classList.add("dimmed");
      }
      if (circle) {
        circle.setAttribute("stroke", id === sel ? "var(--text)" : "var(--bg-elev)");
        circle.setAttribute("stroke-width", id === sel ? "3.2" : "2");
      }
    } else {
      if (isFiltered && !isPrimary) {
        g.classList.add("neighbor-ghost");
      }
      if (circle) {
        circle.setAttribute("stroke", "var(--bg-elev)");
        circle.setAttribute("stroke-width", "2");
      }
    }
  });
}

export function renderGraph(forceRelayout = false) {
  if (!state.graph) return;
  wireGraphPanZoom();

  const svg = document.getElementById("graphSvg");
  const filter = state.graphTypeFilter;
  const allNodes = state.graph.nodes || [];
  const allEdges = state.graph.edges || [];

  // Build visible node set: primary matched nodes + 1-hop connected neighbors when filtered
  const primaryNodes = filter === "all" ? allNodes : allNodes.filter((n) => n.type === filter);
  const primaryIds = new Set(primaryNodes.map((n) => n.id));
  const includedIds = new Set(primaryIds);

  if (filter !== "all") {
    allEdges.forEach((e) => {
      if (primaryIds.has(e.source)) includedIds.add(e.target);
      if (primaryIds.has(e.target)) includedIds.add(e.source);
    });
  }

  const visibleNodes = allNodes.filter((n) => includedIds.has(n.id));
  const visibleEdges = allEdges.filter(
    (e) =>
      includedIds.has(e.source) &&
      includedIds.has(e.target) &&
      (filter === "all" || primaryIds.has(e.source) || primaryIds.has(e.target))
  );

  const layoutKey = `${state.graph.generated_at || ""}|${filter}|${visibleNodes.map((n) => n.id).join(",")}`;
  if (!forceRelayout && layoutKey === cachedLayoutKey && svg.childElementCount > 0) {
    updateGraphHighlight();
    return;
  }

  cachedLayoutKey = layoutKey;
  cachedPrimaryIds = primaryIds;
  cachedPositioned = layoutGraphNodes(visibleNodes, visibleEdges, BASE_W, BASE_H);
  cachedPosById = Object.fromEntries(cachedPositioned.map((n) => [n.id, n]));
  cachedVisibleEdges = visibleEdges;

  cachedNeighbors = {};
  visibleEdges.forEach((e) => {
    (cachedNeighbors[e.source] = cachedNeighbors[e.source] || new Set()).add(e.target);
    (cachedNeighbors[e.target] = cachedNeighbors[e.target] || new Set()).add(e.source);
  });

  const ghostCount = visibleNodes.length - primaryNodes.length;
  const ghostSuffix = ghostCount > 0 ? ` (+${ghostCount} 一跳邻居)` : "";
  document.getElementById("graphStatsMeta").textContent =
    `${primaryNodes.length} 节点${ghostSuffix} · ${visibleEdges.length} 双向边 · ${(state.graph.communities || []).length} 领域聚类`;

  const legend = document.getElementById("communityLegend");
  legend.innerHTML = (state.graph.communities || [])
    .map((c) => `<span class="legend-tag">${escHtml(c.label)} (${c.size})</span>`)
    .join("");

  let html = "<g class='edges'>";
  visibleEdges.forEach((e) => {
    const a = cachedPosById[e.source];
    const b = cachedPosById[e.target];
    if (!a || !b) return;
    const sw = Math.min(1 + (e.weight || 1) * 0.6, 3.2);
    html += `<line class="node-edge" data-source="${escHtml(e.source)}" data-target="${escHtml(e.target)}" x1="${a.x.toFixed(1)}" y1="${a.y.toFixed(1)}" x2="${b.x.toFixed(1)}" y2="${b.y.toFixed(1)}" stroke-width="${sw}" />`;
  });
  html += "</g><g class='nodes'>";

  cachedPositioned.forEach((n) => {
    const r = Math.min(9 + Math.sqrt((n.sources_count || 1) * 3) + (n.degree || 0) * 0.5, 22);
    const color = TYPE_COLORS[n.type] || "var(--accent)";
    const displayBase = n.type === "decision" ? stripAdrPrefix(n.title) : n.title;
    const shortTitle = displayBase.length > 11 ? displayBase.slice(0, 10) + "…" : displayBase;
    html += `
      <g class="graph-node" tabindex="0" role="button" aria-label="${escHtml(n.title)}" data-node-id="${escHtml(n.id)}" transform="translate(${n.x.toFixed(1)},${n.y.toFixed(1)})">
        <title>${escHtml(n.title)} (${escHtml(TYPE_LABELS[n.type] || n.type)} · ${n.sources_count || 0} 源)</title>
        <circle r="${r.toFixed(1)}" fill="${color}" stroke="var(--bg-elev)" stroke-width="2" />
        <text y="${(r + 14).toFixed(1)}" text-anchor="middle">${escHtml(shortTitle)}</text>
      </g>`;
  });
  html += "</g>";
  svg.innerHTML = html;

  svg.querySelectorAll(".graph-node").forEach((g) => {
    const activate = (ev) => {
      ev.stopPropagation();
      const id = g.dataset.nodeId;
      state.selectedNodeId = state.selectedNodeId === id ? null : id;
      updateGraphHighlight();
      if (onNodeHashUpdate) onNodeHashUpdate(state.selectedNodeId);
      if (state.selectedNodeId) inspectGraphNode(state.selectedNodeId);
    };
    g.addEventListener("click", activate);
    g.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        activate(ev);
      }
    });
  });

  applyViewBox();
  updateGraphHighlight();
}

export async function inspectGraphNode(pageId) {
  const box = document.getElementById("graphInspector");
  if (!box) return;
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
      <div class="meta-kv"><span>维护模式</span><strong>${escHtml(p.managed_by || "auto")}</strong></div>
      <div class="meta-kv"><span>信任等级</span><strong>${escHtml(p.confidence)}</strong></div>
      <div class="meta-kv"><span>支撑来源</span><strong>${p.sources_count} 份</strong></div>
      <div class="meta-kv"><span>最近活跃</span><strong>${escHtml(p.updated_at)}</strong></div>
      <div style="margin:14px 0">
        <button class="btn btn-primary" style="width:100%" id="openInReaderBtn">在 Wiki 阅读器中打开</button>
      </div>
      <h4 style="font-size:12px;color:var(--text-muted);margin:14px 0 8px">相邻节点 (${uniqRel.length})</h4>
      <div>
        ${
          uniqRel
            .slice(0, 8)
            .map(
              (r) =>
                `<button class="meta-link-btn" data-jump-node="${escHtml(r.id)}">${escHtml(r.title)}</button>`
            )
            .join("") || "<p class='muted'>暂无关联节点</p>"
        }
      </div>
    `;
    document.getElementById("openInReaderBtn")?.addEventListener("click", () => {
      if (onNavigateToWiki) onNavigateToWiki(p.page_id);
    });
    box.querySelectorAll("[data-jump-node]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.selectedNodeId = btn.dataset.jumpNode;
        updateGraphHighlight();
        if (onNodeHashUpdate) onNodeHashUpdate(state.selectedNodeId);
        inspectGraphNode(state.selectedNodeId);
      });
    });
  } catch (err) {
    box.innerHTML = `<p class="muted">加载失败：${escHtml(err.message)}</p>`;
  }
}
