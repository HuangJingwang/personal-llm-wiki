/* Interactive SVG Knowledge Graph
 *
 * Upgrades:
 * - Decouples physics layout computation from click highlighting (zero layout jump)
 * - Collision-free label placement (flips colliding labels above node + smart 14-char truncation)
 * - Direct node dragging with live edge updates + real cursor-centered wheel zoom & canvas pan
 * - Interactive clickable domain community legend (with color indicators) to isolate clusters
 * - Floating hover preview card + double-click node to jump straight into Wiki Reader
 * - Empty canvas click clears selection AND restores the Inspector empty state
 * - Smart auto-fit framing on narrow viewports so mobile nodes & labels remain crisp
 */

import { api, escHtml } from "./api.js";
import { DOMAIN_COLORS, state, TYPE_COLORS, TYPE_LABELS } from "./state.js";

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

const INSPECTOR_EMPTY_HTML = `
  <div class="empty-state">
    <h3>点击任意知识节点</h3>
    <p>滚轮缩放、拖拽画布平移或直接拖动节点；单击高亮一跳关联网络并查看 OKF 信任信号，双击直接进入 Wiki 阅读；点击下方领域标签可按集群聚焦。</p>
  </div>`;

export function configureGraphCallbacks({ openWikiCallback, nodeSelectCallback }) {
  onNavigateToWiki = openWikiCallback;
  onNodeHashUpdate = nodeSelectCallback;
}

function stripAdrPrefix(title) {
  return String(title || "").replace(/^ADR\s*[:：]\s*/i, "").trim();
}

function formatNodeLabel(node) {
  const base = node.type === "decision" ? stripAdrPrefix(node.title) : String(node.title || "");
  if (base.length <= 14) return base;
  // Avoid cutting mid-ASCII word where possible
  const slice = base.slice(0, 14).replace(/[\s\-/：:]+$/, "");
  return `${slice}…`;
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
    const dist = 42 + (idx % 4) * 26;
    return {
      ...n,
      x: c.x + Math.cos(jitterAngle) * dist,
      y: c.y + Math.sin(jitterAngle) * dist,
      vx: 0,
      vy: 0,
    };
  });

  const byId = Object.fromEntries(positioned.map((n) => [n.id, n]));
  for (let iter = 0; iter < 150; iter++) {
    for (let i = 0; i < positioned.length; i++) {
      for (let j = i + 1; j < positioned.length; j++) {
        const a = positioned[i];
        const b = positioned[j];
        const dx = b.x - a.x || 0.5;
        const dy = b.y - a.y || 0.5;
        const dist2 = dx * dx + dy * dy + 25;
        const dist = Math.sqrt(dist2);
        let force = 7000 / dist2;
        if (dist < 88) force += (88 - dist) * 0.5;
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
      const force = (dist - 160) * 0.019 * Math.min(e.weight || 1, 3);
      const fx = (dx / dist) * force;
      const fy = (dy / dist) * force;
      a.vx += fx;
      a.vy += fy;
      b.vx -= fx;
      b.vy -= fy;
    }
    for (const n of positioned) {
      const c = centers[n.domain] || { x: width / 2, y: height / 2 };
      n.vx += (c.x - n.x) * 0.022;
      n.vy += (c.y - n.y) * 0.022;
      n.vx *= 0.72;
      n.vy *= 0.72;
      n.x = Math.max(92, Math.min(width - 92, n.x + n.vx));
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
    const padX = 104, padY = 56, padBottom = 50;
    for (const n of positioned) {
      n.x = padX + ((n.x - minX) / spanX) * (width - padX * 2);
      n.y = padY + ((n.y - minY) / spanY) * (height - padY - padBottom);
    }
    // Anti-overlap relaxation pass sized to prevent label collision
    for (let pass = 0; pass < 32; pass++) {
      for (let i = 0; i < positioned.length; i++) {
        for (let j = i + 1; j < positioned.length; j++) {
          const a = positioned[i];
          const b = positioned[j];
          const dx = b.x - a.x;
          const dy = b.y - a.y;
          const minDx = 144;
          const minDy = 58;
          if (Math.abs(dx) < minDx && Math.abs(dy) < minDy) {
            const overlapX = (minDx - Math.abs(dx)) * 0.30;
            const overlapY = (minDy - Math.abs(dy)) * 0.44;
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
  } else if (positioned.length === 1) {
    positioned[0].x = width / 2;
    positioned[0].y = height / 2;
  }

  // Greedy label placement: flip label above node if default below-label collides with a placed box
  const placedBoxes = [];
  for (const n of positioned) {
    n._r = Math.min(9 + Math.sqrt((n.sources_count || 1) * 3) + (n.degree || 0) * 0.5, 22);
    n._label = formatNodeLabel(n);
    const estW = Math.max(66, n._label.length * 10.5);
    const estH = 18;
    const belowBox = { x1: n.x - estW / 2, x2: n.x + estW / 2, y1: n.y + n._r + 3, y2: n.y + n._r + 3 + estH };
    const aboveBox = { x1: n.x - estW / 2, x2: n.x + estW / 2, y1: n.y - n._r - 3 - estH, y2: n.y - n._r - 3 };
    const collides = (box) =>
      placedBoxes.some((b) => !(box.x2 < b.x1 || box.x1 > b.x2 || box.y2 < b.y1 || box.y1 > b.y2));

    if (collides(belowBox) && !collides(aboveBox) && n.y > 68) {
      n._labelY = -(n._r + 7);
      placedBoxes.push(aboveBox);
    } else {
      n._labelY = n._r + 14;
      placedBoxes.push(belowBox);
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

export function fitGraphToContent() {
  if (!cachedPositioned.length) {
    viewBox = { x: 0, y: 0, w: BASE_W, h: BASE_H };
    applyViewBox();
    return;
  }
  const narrow = window.innerWidth <= 680;
  if (!narrow && state.graphDomainFilter === "all" && state.graphTypeFilter === "all") {
    viewBox = { x: 0, y: 0, w: BASE_W, h: BASE_H };
    applyViewBox();
    return;
  }
  let minX = Infinity, maxX = -Infinity, minY = Infinity, maxY = -Infinity;
  for (const n of cachedPositioned) {
    if (n.x < minX) minX = n.x;
    if (n.x > maxX) maxX = n.x;
    if (n.y < minY) minY = n.y;
    if (n.y > maxY) maxY = n.y;
  }
  const pad = narrow ? 90 : 120;
  const contentW = Math.max(360, maxX - minX + pad * 2);
  const contentH = Math.max(260, maxY - minY + pad * 2);
  const aspect = BASE_W / BASE_H;
  let w = contentW;
  let h = contentH;
  if (w / h > aspect) {
    h = w / aspect;
  } else {
    w = h * aspect;
  }
  // Cap zoom-in on filtered subsets so labels stay natural
  w = Math.max(BASE_W / 1.85, Math.min(BASE_W, w));
  h = w / aspect;
  const cx = (minX + maxX) / 2;
  const cy = (minY + maxY) / 2;
  viewBox = { x: cx - w / 2, y: cy - h / 2, w, h };
  applyViewBox();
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

function showTooltip(node, clientX, clientY) {
  const tip = document.getElementById("graphTooltip");
  const wrap = tip?.parentElement;
  if (!tip || !wrap || !node) return;
  const rect = wrap.getBoundingClientRect();
  const relX = Math.min(rect.width - 260, Math.max(12, clientX - rect.left + 14));
  const relY = Math.min(rect.height - 110, Math.max(12, clientY - rect.top - 12));
  tip.style.left = `${relX}px`;
  tip.style.top = `${relY}px`;
  tip.innerHTML = `
    <div class="graph-tooltip-meta">${escHtml(TYPE_LABELS[node.type] || node.type)} · ${escHtml(node.community || node.domain)} · ${node.sources_count || 0} 源</div>
    <div class="graph-tooltip-title">${escHtml(node.title)}</div>
    ${node.description ? `<div class="graph-tooltip-desc">${escHtml(node.description.slice(0, 76))}${node.description.length > 76 ? "…" : ""}</div>` : ""}
    <div class="graph-tooltip-hint">单击锁定 · 双击打开 Wiki · 拖动可调整位置</div>
  `;
  tip.classList.remove("hidden");
}

function hideTooltip() {
  document.getElementById("graphTooltip")?.classList.add("hidden");
}

function clearGraphSelection() {
  state.selectedNodeId = null;
  updateGraphHighlight();
  if (onNodeHashUpdate) onNodeHashUpdate(null);
  const box = document.getElementById("graphInspector");
  if (box) box.innerHTML = INSPECTOR_EMPTY_HTML;
}

function wireGraphPanZoom() {
  if (interactionsWired) return;
  const svg = document.getElementById("graphSvg");
  if (!svg) return;
  interactionsWired = true;

  let isPanning = false;
  let didPan = false;
  let startClient = { x: 0, y: 0 };
  let startVB = { x: 0, y: 0 };

  svg.addEventListener(
    "wheel",
    (ev) => {
      ev.preventDefault();
      hideTooltip();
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
    isPanning = true;
    didPan = false;
    hideTooltip();
    startClient = { x: ev.clientX, y: ev.clientY };
    startVB = { x: viewBox.x, y: viewBox.y };
    svg.classList.add("panning");
    svg.setPointerCapture(ev.pointerId);
  });

  svg.addEventListener("pointermove", (ev) => {
    if (!isPanning) return;
    const rect = svg.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const dxPx = ev.clientX - startClient.x;
    const dyPx = ev.clientY - startClient.y;
    if (Math.abs(dxPx) > 3 || Math.abs(dyPx) > 3) didPan = true;
    viewBox.x = startVB.x - (dxPx / rect.width) * viewBox.w;
    viewBox.y = startVB.y - (dyPx / rect.height) * viewBox.h;
    applyViewBox();
  });

  const endPan = () => {
    if (!isPanning) return;
    isPanning = false;
    svg.classList.remove("panning");
  };
  svg.addEventListener("pointerup", endPan);
  svg.addEventListener("pointercancel", endPan);

  svg.addEventListener("click", (ev) => {
    if (didPan) {
      didPan = false;
      return;
    }
    if (!ev.target.closest(".graph-node") && state.selectedNodeId) {
      clearGraphSelection();
    }
  });

  document.getElementById("graphZoomInBtn")?.addEventListener("click", () => zoomAt(1.22));
  document.getElementById("graphZoomOutBtn")?.addEventListener("click", () => zoomAt(0.82));
  document.getElementById("graphResetViewBtn")?.addEventListener("click", () => {
    state.graphDomainFilter = "all";
    renderGraph(true);
    resetGraphView();
  });
}

function wireNodeInteractions(svg) {
  let dragNode = null;
  let dragGroup = null;
  let dragMoved = false;
  let dragStartClient = { x: 0, y: 0 };
  let dragStartPos = { x: 0, y: 0 };

  svg.querySelectorAll(".graph-node").forEach((g) => {
    const id = g.dataset.nodeId;
    const node = cachedPosById[id];

    g.addEventListener("pointerenter", (ev) => {
      if (!dragNode && node) showTooltip(node, ev.clientX, ev.clientY);
    });
    g.addEventListener("pointermove", (ev) => {
      if (!dragNode && node) showTooltip(node, ev.clientX, ev.clientY);
    });
    g.addEventListener("pointerleave", hideTooltip);

    g.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0 || !node) return;
      ev.stopPropagation();
      dragNode = node;
      dragGroup = g;
      dragMoved = false;
      dragStartClient = { x: ev.clientX, y: ev.clientY };
      dragStartPos = { x: node.x, y: node.y };
      g.setPointerCapture(ev.pointerId);
    });

    g.addEventListener("pointermove", (ev) => {
      if (!dragNode || dragGroup !== g) return;
      const rect = svg.getBoundingClientRect();
      if (!rect.width || !rect.height) return;
      const dxPx = ev.clientX - dragStartClient.x;
      const dyPx = ev.clientY - dragStartClient.y;
      if (Math.abs(dxPx) > 4 || Math.abs(dyPx) > 4) {
        dragMoved = true;
        hideTooltip();
      }
      if (!dragMoved) return;
      dragNode.x = dragStartPos.x + (dxPx / rect.width) * viewBox.w;
      dragNode.y = dragStartPos.y + (dyPx / rect.height) * viewBox.h;
      g.setAttribute("transform", `translate(${dragNode.x.toFixed(1)},${dragNode.y.toFixed(1)})`);
      svg.querySelectorAll(".node-edge").forEach((line) => {
        if (line.dataset.source === dragNode.id) {
          line.setAttribute("x1", dragNode.x.toFixed(1));
          line.setAttribute("y1", dragNode.y.toFixed(1));
        } else if (line.dataset.target === dragNode.id) {
          line.setAttribute("x2", dragNode.x.toFixed(1));
          line.setAttribute("y2", dragNode.y.toFixed(1));
        }
      });
    });

    const endNodeDrag = () => {
      dragNode = null;
      dragGroup = null;
    };
    g.addEventListener("pointerup", endNodeDrag);
    g.addEventListener("pointercancel", endNodeDrag);

    const activate = (ev) => {
      ev.stopPropagation();
      if (dragMoved) {
        dragMoved = false;
        return;
      }
      if (state.selectedNodeId === id) {
        clearGraphSelection();
      } else {
        state.selectedNodeId = id;
        updateGraphHighlight();
        if (onNodeHashUpdate) onNodeHashUpdate(id);
        inspectGraphNode(id);
      }
    };

    g.addEventListener("click", activate);
    g.addEventListener("dblclick", (ev) => {
      ev.stopPropagation();
      hideTooltip();
      if (onNavigateToWiki) onNavigateToWiki(id);
    });
    g.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        activate(ev);
      }
    });
  });
}

/**
 * Update ONLY visual selection & 1-hop highlight classes without recomputing layout!
 */
export function updateGraphHighlight() {
  const svg = document.getElementById("graphSvg");
  if (!svg) return;
  const sel = state.selectedNodeId && cachedPosById[state.selectedNodeId] ? state.selectedNodeId : null;
  const selNeighbors = sel ? cachedNeighbors[sel] || new Set() : null;
  const isFiltered = state.graphTypeFilter !== "all" || state.graphDomainFilter !== "all";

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
  const typeFilter = state.graphTypeFilter;
  const domainFilter = state.graphDomainFilter;
  const allNodes = state.graph.nodes || [];
  const allEdges = state.graph.edges || [];

  const isFiltered = typeFilter !== "all" || domainFilter !== "all";
  const primaryNodes = allNodes.filter((n) => {
    if (typeFilter !== "all" && n.type !== typeFilter) return false;
    if (domainFilter !== "all" && n.domain !== domainFilter) return false;
    return true;
  });
  const primaryIds = new Set(primaryNodes.map((n) => n.id));
  const includedIds = new Set(primaryIds);

  if (isFiltered) {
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
      (!isFiltered || primaryIds.has(e.source) || primaryIds.has(e.target))
  );

  // Render interactive clickable domain community legend
  const legend = document.getElementById("communityLegend");
  if (legend) {
    const comms = state.graph.communities || [];
    legend.innerHTML =
      `<button type="button" class="legend-tag ${domainFilter === "all" ? "active" : ""}" data-domain-filter="all">全部领域 (${allNodes.length})</button>` +
      comms
        .map((c) => {
          const domColor = DOMAIN_COLORS[c.id] || "var(--accent)";
          return `<button type="button" class="legend-tag ${domainFilter === c.id ? "active" : ""}" data-domain-filter="${escHtml(c.id)}"><span class="legend-dot" style="background:${domColor}"></span>${escHtml(c.label)} (${c.size})</button>`;
        })
        .join("");

    legend.querySelectorAll("[data-domain-filter]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const nextDom = btn.dataset.domainFilter;
        state.graphDomainFilter = state.graphDomainFilter === nextDom ? "all" : nextDom;
        renderGraph(true);
        fitGraphToContent();
      });
    });
  }

  const layoutKey = `${state.graph.generated_at || ""}|${typeFilter}|${domainFilter}|${visibleNodes.map((n) => n.id).join(",")}`;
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
    const r = n._r;
    const color = TYPE_COLORS[n.type] || "var(--accent)";
    html += `
      <g class="graph-node" tabindex="0" role="button" aria-label="${escHtml(n.title)}" data-node-id="${escHtml(n.id)}" transform="translate(${n.x.toFixed(1)},${n.y.toFixed(1)})">
        <circle r="${r.toFixed(1)}" fill="${color}" stroke="var(--bg-elev)" stroke-width="2" />
        <text y="${n._labelY.toFixed(1)}" text-anchor="middle">${escHtml(n._label)}</text>
      </g>`;
  });
  html += "</g>";
  svg.innerHTML = html;

  wireNodeInteractions(svg);
  fitGraphToContent();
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
      <div style="margin:14px 0;display:flex;gap:8px">
        <button class="btn btn-primary" style="flex:1" id="openInReaderBtn">在 Wiki 阅读器中打开</button>
        <button class="btn btn-ghost btn-sm" id="clearNodeInspectBtn" title="取消选中">✕</button>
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
    document.getElementById("clearNodeInspectBtn")?.addEventListener("click", clearGraphSelection);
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
