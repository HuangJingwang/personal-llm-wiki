/* View 4: Audit, Sanitizer Breakdown, Filterable Lint Issues (Markdown parsed) & Audit Logs */

import { api, escHtml, showToast } from "../api.js";
import { renderInlineMarkdown } from "../markdown.js";
import { state } from "../state.js";

let onNavigateToWiki = null;
let onRefreshHealth = null;
let auditControlsWired = false;

export function configureAuditCallbacks({ openWikiCallback, refreshHealthCallback }) {
  onNavigateToWiki = openWikiCallback;
  onRefreshHealth = refreshHealthCallback;
}

function wireAuditControls() {
  if (auditControlsWired) return;
  auditControlsWired = true;

  document.querySelectorAll("#lintSeverityFilters [data-lint-sev]").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.lintSeverityFilter = btn.dataset.lintSev;
      document.querySelectorAll("#lintSeverityFilters [data-lint-sev]").forEach((b) => {
        b.classList.toggle("active", b.dataset.lintSev === state.lintSeverityFilter);
      });
      renderAudit();
    });
  });

  document.getElementById("runLintBtn")?.addEventListener("click", async (ev) => {
    const btn = ev.currentTarget;
    btn.disabled = true;
    btn.textContent = "巡检中...";
    try {
      const res = await api("/api/actions/lint", { method: "POST", body: JSON.stringify({}) });
      await loadAudit();
      if (onRefreshHealth) await onRefreshHealth();
      showToast(`健康巡检完成：${res.lint.health_score}/100（${res.lint.summary.total_issues} 条提示）`);
    } catch (err) {
      showToast(`健康巡检失败：${err.message}`);
    } finally {
      btn.disabled = false;
      btn.textContent = "重新运行巡检";
    }
  });
}

export async function loadAudit() {
  wireAuditControls();
  try {
    state.audit = await api("/api/audit");
    renderAudit();
  } catch (err) {
    showToast(`审计数据加载失败: ${err.message}`);
  }
}

export function renderAudit() {
  if (!state.audit) return;
  wireAuditControls();
  const { stats, lint, runs, logs } = state.audit;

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
      <div class="kpi-sub">断链 ${lint.summary.broken_links} · 缺盘 ${lint.summary.missing_files_on_disk || 0} · 泄露 ${lint.summary.sanitization_leaks}</div>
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
        <div class="bar-row-top"><span><code>${escHtml(cat)}</code></span><strong class="nowrap">${count} 处</strong></div>
        <div class="bar-track"><div class="bar-fill" style="width:${Math.max(4, (count / maxRed) * 100)}%"></div></div>
      </div>`
        )
        .join("")
    : "<p class='muted'>暂无脱敏拦截记录。</p>";

  const scoreBadge = document.getElementById("lintScoreBadge");
  scoreBadge.textContent = `${lint.health_score} / 100`;
  scoreBadge.className = `badge ${lint.health_score >= 90 ? "badge-ok" : lint.health_score >= 70 ? "badge-warn" : "badge-danger"}`;

  const sevFilter = state.lintSeverityFilter || "all";
  const allIssues = lint.issues || [];
  const filteredIssues =
    sevFilter === "all" ? allIssues : allIssues.filter((i) => i.severity === sevFilter);

  const issBox = document.getElementById("lintIssuesList");
  issBox.innerHTML = filteredIssues.length
    ? filteredIssues
        .map(
          (i) => `
      <div class="issue-item ${escHtml(i.severity)}">
        <strong>[${escHtml(i.severity.toUpperCase())}] ${escHtml(i.code)}</strong>
        ${
          i.page_id
            ? `<button class="issue-page-btn" data-audit-page="${escHtml(i.page_id)}" title="点击跳转到 Wiki 卡片">${escHtml(i.page_id)}</button>`
            : ""
        }
        — <span class="issue-msg">${renderInlineMarkdown(i.message)}</span>
      </div>`
        )
        .join("")
    : `<div class='issue-item info'>${allIssues.length ? "当前严重度筛选下无异常条目。" : "全部巡检通过，无异常。"}</div>`;

  issBox.querySelectorAll("[data-audit-page], [data-wikilink]").forEach((el) => {
    el.addEventListener("click", (ev) => {
      ev.preventDefault();
      const pid = el.dataset.auditPage || el.dataset.wikilink;
      if (onNavigateToWiki && pid) onNavigateToWiki(pid);
    });
  });

  document.getElementById("runCountLabel").textContent = `最近 ${(runs || []).length} 次执行记录`;
  document.getElementById("auditRunsTbody").innerHTML = (runs || [])
    .map((r) => {
      const det = r.details || {};
      const modeLabel =
        det.fallback_reason && det.requested_mode
          ? `${r.mode} (req:${det.requested_mode})`
          : r.mode;
      return `
      <tr>
        <td><code>#${r.run_id}</code></td>
        <td><strong>${escHtml(r.action)}</strong></td>
        <td><code>${escHtml(modeLabel)}</code></td>
        <td class="nowrap">+${r.ingested_count} / ~${r.updated_count} / =${r.skipped_count}</td>
        <td>${r.total_redactions}</td>
        <td class="nowrap"><code>${escHtml(r.finished_at)}</code></td>
      </tr>`;
    })
    .join("");

  const logBox = document.getElementById("auditLogsList");
  const logLabel = document.getElementById("auditLogCountLabel");
  if (logLabel) logLabel.textContent = `最近 ${(logs || []).length} 条事件`;
  if (logBox) {
    logBox.innerHTML =
      logs && logs.length
        ? logs
            .map(
              (lg) => `
          <div class="issue-item info">
            <strong>[${escHtml(lg.event_type)}]</strong>
            <span class="muted">${escHtml(lg.created_at)}</span><br/>
            <span class="issue-msg">${renderInlineMarkdown(lg.summary)}</span>
          </div>`
            )
            .join("")
        : "<div class='issue-item info'>暂无审计事件记录。</div>";
  }
}
