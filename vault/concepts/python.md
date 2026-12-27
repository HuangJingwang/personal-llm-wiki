---
okf_version: "0.2"
type: "Concept"
id: "concept/python"
slug: "python"
title: "候选概念：Python"
description: "由动态候选发现引擎从 2 份尚未归类的原始来源中自动聚合的主题「Python」，建议人工审阅后补充定义或合并至既有概念卡片。"
domain: "ai-agent"
tags: ["Python", "candidate-concept", "ai-agent"]
status: "draft"
confidence: "low"
sources_count: 2
source_latest_at: "2026-12-27"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "aster:agentic-self-heal-harness"
    title: "Agentic Self-Heal Harness"
    date: "2026-12-27"
    kind: "aster_project"
  - source_id: "aster:brushup"
    title: "brushup"
    date: "2026-04-01"
    kind: "aster_project"
links: ["[[concept/voice-agent|Voice Agent 与实时语音架构]]", "[[concept/pipecat-and-realtime-pipeline|Pipecat、LiveKit 与实时音视频 Pipeline]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# 候选概念：Python

> **领域**：`AI Agent 与多模态系统` ｜ **状态**：`draft` ｜ **信任等级**：`low` ｜ **支撑来源**：2 份 ｜ **最近活跃**：`2026-12-27`

## 核心定义与边界

由动态候选发现引擎从 2 份尚未归类的原始来源中自动聚合的主题「Python」，建议人工审阅后补充定义或合并至既有概念卡片。

## 核心机制与知识骨架

- 为什么做这个框架
- 六阶段闭环设计
- 快速体验
- 仓库与版本
- 项目说明

## 实践边界与关键取舍

- WorktreeIsolator（隔离分支与安全护栏）：每个工单在独立 git worktree 与 autofix/<ticket-id 分支执行，强制校验改动文件数、行数上限、禁止路径与禁止净删断言，且绝不触碰主分支。

## 个人认知与实践演进时间线

- `2026-04-01` **brushup** (`aster_project`) — 面向刷题复盘的效率工具，覆盖 LeetCode 同步、间隔复习、AI 代码分析、简历优化和模拟面试等流程。
- `2026-12-27` **Agentic Self-Heal Harness** (`aster_project`) — 零第三方核心依赖的 Agentic 工程自愈框架：将确定性验证、不可变脱敏证据归档、故障指纹归因、隔离 Git Worktree 修复与 4 层防循环熔断账本收口成可复用闭环。

## 双向关联网络

### 相邻概念节点

- [[concept/voice-agent|Voice Agent 与实时语音架构]]
- [[concept/pipecat-and-realtime-pipeline|Pipecat、LiveKit 与实时音视频 Pipeline]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `aster:agentic-self-heal-harness` | Agentic Self-Heal Harness | `aster_project` | `2026-12-27` |
| `aster:brushup` | brushup | `aster_project` | `2026-04-01` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
