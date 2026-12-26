---
okf_version: "0.2"
type: "Draft"
id: "draft/blog-topic-pool"
slug: "blog-topic-pool"
title: "个人博客高复利选题池（空白主题分析）"
description: "交叉比对近 30 天高频工程主题、脱敏经验包与已发布的 61 篇 Aster 文章，识别高含金量未写主题。"
domain: "knowledge-architecture"
tags: ["博客选题", "practical-tech-writing", "知识空白"]
status: "active"
confidence: "high"
sources_count: 106
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "git:ai-meeting-assistant:30d"
    title: "ai-meeting-assistant 近 30d 工程演进主题"
    date: "2026-12-27"
    kind: "git_theme_30d"
  - source_id: "git:ai-meeting-assistant:7d"
    title: "ai-meeting-assistant 近 7d 工程演进主题"
    date: "2026-12-27"
    kind: "git_theme_7d"
  - source_id: "exp:qa-experiences:EXP-GEN-20261204-01"
    title: "所有新增桌面 Runner 必须强制接入 --keep-test-data 保留测试数据契约"
    date: "2026-12-04"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-005"
    title: "写操作落库后必须跨视图核对列表投影与侧栏聚合计数"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "git-cluster:ai-evals-and-virtual-replayer"
    title: "高频工程主题：AI 系统自动化评测体系（Datasets / Graders / Judges / Replayer）"
    date: "2026-12-27"
    kind: "git_theme_cluster"
  - source_id: "git-cluster:performance-and-contract-testing"
    title: "高频工程主题：性能压测（k6）与接口契约自动化验证"
    date: "2026-12-22"
    kind: "git_theme_cluster"
links: ["[[draft/outline-01-llm-structured-output-grounding|strict json_schema 不是银弹：LLM 结构化输出容错与确定性 Grounding 实践]]", "[[draft/outline-02-multimodal-screen-vision-scroll-settle|让 AI 看懂共享屏幕之后：字幕遮罩、滚动防抖与代表性配图选配]]", "[[draft/outline-03-anti-bypass-ui-overlay-e2e-engineering|复杂工作台自动化测试为什么总漏 Bug？浮层治理与 Anti-Bypass 实战]]"]
---

# 个人博客高复利选题池（空白主题分析）

> **分析基准**：已比对 **61 篇** Aster 已发布文章/项目与近期工程提交主题、经验包及 Inbox 笔记；写作骨架全面对齐 `practical-tech-writing`（问题驱动、直接陈述、重事实与边界、无实测不编数据）。

## 优先级选题矩阵

| 排名 | 机会分 | 空白类型 | 推荐选题 | 领域 | 支撑证据 | 已有相邻文章 |
|---|---|---|---|---|---|---|
| #1 | **97.0** | `空白高优选题` | strict json_schema 不是银弹：LLM 结构化输出容错与确定性 Grounding 实践 | `AI Agent 与多模态系统` | 4 源 / 23 commits | 从 RAG 到 OKF 0.2：让会议助手用对知识（上）；从 RAG 到 OKF 0.2：让会议助手用对知识（中） |
| #2 | **89.6** | `空白高优选题` | 让 AI 看懂共享屏幕之后：字幕遮罩、滚动防抖与代表性配图选配 | `AI Agent 与多模态系统` | 5 源 / 8 commits | 无直接重叠 |
| #3 | **85.0** | `空白高优选题` | 复杂工作台自动化测试为什么总漏 Bug？浮层治理与 Anti-Bypass 实战 | `自动化测试、Evals 与质量门禁` | 14 源 / 14 高危坑 | 无直接重叠 |
| #4 | **85.0** | `空白高优选题` | 事务内先查后改踩出的自死锁与 ES 延迟坑：写后跨视图一致性实践 | `高并发后端与分布式基础` | 5 源 / 5 高危坑 | 【Elasticsearch】深入理解倒排索引！；【MongoDB应用设计技巧】适合于小白的MongoDB设计第一课 |
| #5 | **77.7** | `空白高优选题` | 从靠体感验收走向可回放闭环：AI 会议理解系统的 Evals 架构设计 | `自动化测试、Evals 与质量门禁` | 4 源 / 6 commits | 无直接重叠 |
| #6 | **60.1** | `空白高优选题` | 用 Grafana k6 把接口契约与性能基线做成可重复执行的研发门禁 | `自动化测试、Evals 与质量门禁` | 2 源 / 3 commits / 1 高危坑 | 无直接重叠 |

## 已自动生成的深度写作大纲（可直接开写）

1. [[draft/outline-01-llm-structured-output-grounding|strict json_schema 不是银弹：LLM 结构化输出容错与确定性 Grounding 实践]]（`空白高优选题` · 机会分 **97.0** · 文章类型：`业务实战 / 方案演进`）
2. [[draft/outline-02-multimodal-screen-vision-scroll-settle|让 AI 看懂共享屏幕之后：字幕遮罩、滚动防抖与代表性配图选配]]（`空白高优选题` · 机会分 **89.6** · 文章类型：`调研与落地历程博客`）
3. [[draft/outline-03-anti-bypass-ui-overlay-e2e-engineering|复杂工作台自动化测试为什么总漏 Bug？浮层治理与 Anti-Bypass 实战]]（`空白高优选题` · 机会分 **85.0** · 文章类型：`业务实战 / 方案选型`）
