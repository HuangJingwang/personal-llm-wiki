---
okf_version: "0.2"
type: "Decision"
id: "decision/adr-deterministic-grounding-over-post-regex"
slug: "adr-deterministic-grounding-over-post-regex"
title: "ADR：移除后置正则语义裁判，转向确定性 Grounding 与自动化 Evals"
description: "停止用不断膨胀的正则补丁猜测 LLM 语义是否正确，改为显式证据绑定、条目级裁剪与离线评测闭环。"
domain: "ai-agent"
tags: ["ADR", "架构决策", "ai-agent"]
status: "accepted"
confidence: "high"
sources_count: 6
source_latest_at: "2026-12-27"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "inbox:2026-12-25-structured-output-notes"
    title: "工程随笔：LLM 结构化输出容错与确定性 Grounding 备忘"
    date: "2026-12-25"
    kind: "inbox_note"
  - source_id: "git-cluster:llm-structured-output-and-grounding"
    title: "高频工程主题：LLM 结构化输出容错、自愈重试与确定性 Grounding"
    date: "2026-12-25"
    kind: "git_theme_cluster"
  - source_id: "git-cluster:ai-evals-and-virtual-replayer"
    title: "高频工程主题：AI 系统自动化评测体系（Datasets / Graders / Judges / Replayer）"
    date: "2026-12-27"
    kind: "git_theme_cluster"
  - source_id: "git:ai-meeting-assistant:7d"
    title: "ai-meeting-assistant 近 7d 工程演进主题"
    date: "2026-12-27"
    kind: "git_theme_7d"
  - source_id: "git:ai-meeting-assistant:30d"
    title: "ai-meeting-assistant 近 30d 工程演进主题"
    date: "2026-12-27"
    kind: "git_theme_30d"
  - source_id: "aster:juejin-7645208859775418403"
    title: "【AI会议纪要实践】mapReduce、RAG 与结构化输出"
    date: "2026-05-30"
    kind: "aster_post"
links: ["[[concept/llm-structured-output-grounding|LLM 结构化输出容错与确定性 Grounding]]", "[[concept/llm-evaluation-and-replayer|LLM & Voice Agent 自动化评测体系]]", "[[pattern/llm-structured-output-resilience|LLM 结构化输出容错、条目级降级与确定性 Grounding]]"]
---

# ADR：移除后置正则语义裁判，转向确定性 Grounding 与自动化 Evals

> **决策状态**：`Accepted` ｜ **领域**：`AI Agent 与多模态系统` ｜ **依据来源**：6 份

## 背景与约束 (Context)

会议理解与会后成果迭代中，曾尝试通过后置正则检查决议词、条件词和伪置信度门禁来拦截幻觉，导致误杀率上升且规则互相打架。

## 核心决策 (Decision)

移除脆弱的后置正则语义裁判与伪置信度门禁；在协议层做好 strict json_schema 降级和单次纠偏，在证据层绑定显式来源引用，把质量守护交给包含 Datasets / Graders / Judges / Virtual Replayer 的离线 Evals。

## 放弃的备选方案

- 继续堆叠后置正则黑名单：维护熵增极快，无法覆盖自然口语变体，容易误伤正常总结。

## 权衡取舍与代价 (Trade-offs)

- 前期需要投入建设可回放的评测数据集与多维打分标准；
- 线上需配合条目级软告警观测边界案例并持续反哺评测集。

## 何时重新评估 (Revisit Conditions)

- 仅在硬性合规红线（如脱敏、格式语法校验）保留确定性规则，语义判断持续交由 Evals + Grounding 演进。

## 关联知识节点

- [[concept/llm-structured-output-grounding|LLM 结构化输出容错与确定性 Grounding]]
- [[concept/llm-evaluation-and-replayer|LLM & Voice Agent 自动化评测体系]]
- [[pattern/llm-structured-output-resilience|LLM 结构化输出容错、条目级降级与确定性 Grounding]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `inbox:2026-12-25-structured-output-notes` | 工程随笔：LLM 结构化输出容错与确定性 Grounding 备忘 | `inbox_note` | `2026-12-25` |
| `git-cluster:llm-structured-output-and-grounding` | 高频工程主题：LLM 结构化输出容错、自愈重试与确定性 Grounding | `git_theme_cluster` | `2026-12-25` |
| `git-cluster:ai-evals-and-virtual-replayer` | 高频工程主题：AI 系统自动化评测体系（Datasets / Graders / Judges / Replayer） | `git_theme_cluster` | `2026-12-27` |
| `git:ai-meeting-assistant:7d` | ai-meeting-assistant 近 7d 工程演进主题 | `git_theme_7d` | `2026-12-27` |
| `git:ai-meeting-assistant:30d` | ai-meeting-assistant 近 30d 工程演进主题 | `git_theme_30d` | `2026-12-27` |
| `aster:juejin-7645208859775418403` | 【AI会议纪要实践】mapReduce、RAG 与结构化输出 | `aster_post` | `2026-05-30` |
