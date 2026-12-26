---
okf_version: "0.2"
type: "Pattern"
pattern_kind: "engineering-pattern"
severity: "high"
id: "pattern/llm-structured-output-resilience"
slug: "llm-structured-output-resilience"
title: "LLM 结构化输出容错、条目级降级与确定性 Grounding"
description: "用协议降级、定向 JSON 修复、条目级优雅裁剪与可溯源 Grounding，替代脆弱的后置正则语义硬拦截。"
domain: "ai-agent"
tags: ["engineering-pattern", "high", "ai-agent"]
status: "active"
confidence: "high"
sources_count: 4
source_latest_at: "2026-12-27"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "git-cluster:llm-structured-output-and-grounding"
    title: "高频工程主题：LLM 结构化输出容错、自愈重试与确定性 Grounding"
    date: "2026-12-25"
    kind: "git_theme_cluster"
  - source_id: "inbox:2026-12-25-structured-output-notes"
    title: "工程随笔：LLM 结构化输出容错与确定性 Grounding 备忘"
    date: "2026-12-25"
    kind: "inbox_note"
  - source_id: "git:ai-meeting-assistant:30d"
    title: "ai-meeting-assistant 近 30d 工程演进主题"
    date: "2026-12-27"
    kind: "git_theme_30d"
  - source_id: "git:ai-meeting-assistant:7d"
    title: "ai-meeting-assistant 近 7d 工程演进主题"
    date: "2026-12-27"
    kind: "git_theme_7d"
links: ["[[concept/llm-structured-output-grounding|LLM 结构化输出容错与确定性 Grounding]]", "[[concept/llm-evaluation-and-replayer|LLM & Voice Agent 自动化评测体系]]"]
---

# LLM 结构化输出容错、条目级降级与确定性 Grounding

> **卡片类型**：`工程模式 (Pattern)` ｜ **风险等级**：`high` ｜ **领域**：`AI Agent 与多模态系统` ｜ **来源证据**：4 份

## 问题场景

复杂会议理解、阶段纪要与会后成果输出需要稳定 JSON 结构，但不同模型网关对 strict json_schema 支持不一，常出现 200 invalid_json 或超长截断。

## 根因剖析

过度依赖单一模型严格模式，或试图在输出后叠加大量正则规则充当语义裁判，既容易被特殊引号/截断击穿，又会误杀合法口语表达。

## 解法要点与防线

- 检测到 200 invalid_json 时自动降级 schema 约束并触发单次带错误上下文的自愈重试；
- 针对未转义引号、Markdown 反斜杠与超长截断提供确定性修复和分段处理；
- 单条内容出现证据瑕疵时执行条目级优雅裁剪 + 软告警，保留其余高价值条目；
- 移除脆性后置正则语义裁判，改为显式来源 ID（如 visualFrameIds/原话引用）配合离线 Evals 回归。

## 权衡取舍

- 单次自愈重试会小幅增加尾部延迟和 Token 成本，必须严格限制重试上限为 1 次；
- 放松硬拦截后需要完善的离线评测集兜底质量回归。

## PR 前自查清单

- [ ] 模型结构化输出是否兼容 HTTP 200 invalid_json 降级与单次纠偏重试
- [ ] 是否存在把整份成果直接丢弃的过严校验，是否已改为条目级优雅裁剪
- [ ] 是否避免使用脆弱正则做语义裁判，改用确定性引用 Grounding 与 Evals 验证
## 关联概念

- [[concept/llm-structured-output-grounding|LLM 结构化输出容错与确定性 Grounding]]
- [[concept/llm-evaluation-and-replayer|LLM & Voice Agent 自动化评测体系]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `git-cluster:llm-structured-output-and-grounding` | 高频工程主题：LLM 结构化输出容错、自愈重试与确定性 Grounding | `git_theme_cluster` | `2026-12-25` |
| `inbox:2026-12-25-structured-output-notes` | 工程随笔：LLM 结构化输出容错与确定性 Grounding 备忘 | `inbox_note` | `2026-12-25` |
| `git:ai-meeting-assistant:30d` | ai-meeting-assistant 近 30d 工程演进主题 | `git_theme_30d` | `2026-12-27` |
| `git:ai-meeting-assistant:7d` | ai-meeting-assistant 近 7d 工程演进主题 | `git_theme_7d` | `2026-12-27` |
