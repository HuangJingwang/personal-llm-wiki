/* Shared Workbench State & Constants */

export const state = {
  view: "graph",
  graph: null,
  graphTypeFilter: "all",
  graphDomainFilter: "all",
  selectedNodeId: null,
  pages: [],
  wikiTypeFilter: "",
  activePage: null,
  activeSourcePreview: null,
  studio: null,
  studioTab: "review",
  reviewDays: 7,
  activeReviewId: "",
  activeBlogDocId: "pool",
  activeChecklistDomain: "all",
  activeChecklistSeverity: "all",
  audit: null,
  lintSeverityFilter: "all",
  llmConfigured: false,
  llmModel: "",
  mobileWikiSidebarOpen: false,
};

export const TYPE_COLORS = {
  concept: "var(--concept)",
  pattern: "var(--pattern)",
  decision: "var(--decision)",
};

export const DOMAIN_COLORS = {
  "ai-agent": "#2c5f8a",
  "knowledge-architecture": "#60418c",
  "backend-distributed": "#a84922",
  "testing-qa": "#255b43",
  "frontend-ui": "#b36b00",
  "security-auth": "#9e2a2b",
  "general-engineering": "#52606d",
};

export const TYPE_LABELS = {
  concept: "概念 Concept",
  pattern: "模式 Pattern",
  decision: "决策 ADR",
  review: "周复盘",
  draft: "博客草稿",
  checklist: "避坑清单",
};

export const DOMAIN_LABELS = {
  all: "全领域",
  "ai-agent": "AI Agent 与多模态系统",
  "knowledge-architecture": "知识架构与 OKF / RAG",
  "backend-distributed": "高并发后端与分布式基础",
  "testing-qa": "自动化测试、Evals 与质量门禁",
  "frontend-ui": "前端交互与浮层治理",
  "security-auth": "权限模型与安全防线",
  "general-engineering": "通用工程实践",
};
