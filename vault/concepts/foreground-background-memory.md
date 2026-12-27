---
okf_version: "0.2"
type: "Concept"
id: "concept/foreground-background-memory"
slug: "foreground-background-memory"
title: "前后台分离与 Agent 长期记忆管理"
description: "将低延迟交互主链路与后台异步记忆整理、工具写操作、长期上下文沉淀解耦，兼顾实时体验与记忆一致性。"
domain: "ai-agent"
tags: ["前后台分离", "记忆管理", "长期记忆", "Agent"]
status: "active"
confidence: "high"
sources_count: 3
source_latest_at: "2026-11-25"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "aster:voice-agent-practice-03-background-memory"
    title: "Voice Agent 实践与落地（三）：前后台分离与记忆管理"
    date: "2026-11-15"
    kind: "aster_post"
  - source_id: "aster:voice-agent-practice-04-write-once"
    title: "Voice Agent 实践与落地（四）：工具调用超时，怎样重试才不会重复写入？"
    date: "2026-11-22"
    kind: "aster_post"
  - source_id: "aster:qq-fish"
    title: "我在 QQ 里养了一只大肥鱼"
    date: "2026-11-16"
    kind: "aster_project"
links: ["[[concept/voice-agent|Voice Agent 与实时语音架构]]", "[[concept/rag-and-okf-wiki|从 RAG 到 OKF 0.2 与编译型 LLM Wiki]]", "[[concept/websocket-high-concurrency|WebSocket 高并发网关与消息可靠投递]]", "[[pattern/foreground-background-separation|前后台分离与异步记忆编排模式]]", "[[pattern/write-once-idempotent-tool-retry|Agent 工具调用超时与 Write-Once 幂等重试模式]]", "[[decision/adr-foreground-background-voice-architecture|ADR：Voice Agent 采用前后台分离架构并强制写工具 Write-Once]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# 前后台分离与 Agent 长期记忆管理

> **领域**：`AI Agent 与多模态系统` ｜ **状态**：`active` ｜ **信任等级**：`high` ｜ **支撑来源**：3 份 ｜ **最近活跃**：`2026-11-25`

## 核心定义与边界

将低延迟交互主链路与后台异步记忆整理、工具写操作、长期上下文沉淀解耦，兼顾实时体验与记忆一致性。

## 核心机制与知识骨架

- 创建请求发出以后，谁还在听？
- 接到“改成明天下午五点”
- 修改先受理，写入等回执
- 截止时间改好了，播报被打断呢？
- 第一次发送时，给这笔创建一个键
- 按原键查了一次，为什么还不能换键？
- 用户改口，哪些操作要另起一笔？
- 怎么验证真的只有一份提案
- 这条鱼，是大家一笔一笔养出来的
- 鱼塘里，已经有人给她发剑了

## 实践边界与关键取舍

- 代码再检查会话权限、冷却和额度，防止热情突然发展成刷屏。

## 个人认知与实践演进时间线

- `2026-11-15` **Voice Agent 实践与落地（三）：前后台分离与记忆管理** (`aster_post`) — 从 Agent 执行模型出发，讲清前后台分工、第二句话的三种去向、写入一致性与记忆同步；对照 Codex、Pipecat、LiveKit，说明 Mina 的实现与取舍。
- `2026-11-16` **我在 QQ 里养了一只大肥鱼** (`aster_project`) — 因为可爱，把大肥鱼接进了 QQ。逛一圈鲸鱼娘的二创鱼塘，再看看我们怎么给她装上记忆、表情包和软乎乎的声音——顺便给铲屎官安排一点运维工作。
- `2026-11-22` **Voice Agent 实践与落地（四）：工具调用超时，怎样重试才不会重复写入？** (`aster_post`) — 创建请求超时，再查回执仍为空。沿一笔提案写入说明为什么重试要用原操作 ID、什么时候该换键，以及如何验证最终只创建了一份。

## 双向关联网络

### 关联工程模式与反模式

- [[pattern/foreground-background-separation|前后台分离与异步记忆编排模式]]
- [[pattern/write-once-idempotent-tool-retry|Agent 工具调用超时与 Write-Once 幂等重试模式]]

### 关联架构决策（ADR）

- [[decision/adr-foreground-background-voice-architecture|ADR：Voice Agent 采用前后台分离架构并强制写工具 Write-Once]]

### 相邻概念节点

- [[concept/voice-agent|Voice Agent 与实时语音架构]]
- [[concept/rag-and-okf-wiki|从 RAG 到 OKF 0.2 与编译型 LLM Wiki]]
- [[concept/websocket-high-concurrency|WebSocket 高并发网关与消息可靠投递]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `aster:voice-agent-practice-03-background-memory` | Voice Agent 实践与落地（三）：前后台分离与记忆管理 | `aster_post` | `2026-11-15` |
| `aster:voice-agent-practice-04-write-once` | Voice Agent 实践与落地（四）：工具调用超时，怎样重试才不会重复写入？ | `aster_post` | `2026-11-22` |
| `aster:qq-fish` | 我在 QQ 里养了一只大肥鱼 | `aster_project` | `2026-11-16` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
