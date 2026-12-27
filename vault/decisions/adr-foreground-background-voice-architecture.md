---
okf_version: "0.2"
type: "Decision"
id: "decision/adr-foreground-background-voice-architecture"
slug: "adr-foreground-background-voice-architecture"
title: "ADR：Voice Agent 采用前后台分离架构并强制写工具 Write-Once"
description: "实时语音通道专注低延迟交互，记忆整理与外部写操作下沉后台并配齐幂等防重机制。"
domain: "ai-agent"
tags: ["ADR", "架构决策", "ai-agent"]
status: "accepted"
confidence: "high"
sources_count: 17
source_latest_at: "2026-12-27"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "aster:voice-agent-practice-03-background-memory"
    title: "Voice Agent 实践与落地（三）：前后台分离与记忆管理"
    date: "2026-11-15"
    kind: "aster_post"
  - source_id: "aster:mina-agent-architecture"
    title: "Mina Agent 架构设计 · 从多路输入流到可控输出流"
    date: "2026-12-14"
    kind: "aster_post"
  - source_id: "aster:voice-agent-practice-02-realtime-pipeline"
    title: "Voice Agent 实践与落地（二）：从唤醒到多轮对话，拆解实时语音链路"
    date: "2026-11-14"
    kind: "aster_post"
  - source_id: "aster:voice-agent-practice-04-testing-and-evaluation"
    title: "Voice Agent 实践与落地（五）：让 AI 当测试用户，给语音 Agent 跑评测"
    date: "2026-11-23"
    kind: "aster_post"
  - source_id: "aster:voice-agent-practice-01-model-integration"
    title: "Voice Agent 实践与落地（一）——模型接入"
    date: "2026-10-19"
    kind: "aster_post"
  - source_id: "aster:voice-agent-practice-04-write-once"
    title: "Voice Agent 实践与落地（四）：工具调用超时，怎样重试才不会重复写入？"
    date: "2026-11-22"
    kind: "aster_post"
  - source_id: "aster:voice-ai-and-voice-agents-primer-zh"
    title: "Voice AI 与 Voice Agent：图解入门指南（译）"
    date: "2026-12-01"
    kind: "aster_post"
  - source_id: "aster:mina-meeting-video"
    title: "用 Codex 做了一段 Mina 演示视频"
    date: "2026-11-12"
    kind: "aster_post"
links: ["[[concept/voice-agent|Voice Agent 与实时语音架构]]", "[[concept/pipecat-and-realtime-pipeline|Pipecat、LiveKit 与实时音视频 Pipeline]]", "[[concept/foreground-background-memory|前后台分离与 Agent 长期记忆管理]]", "[[pattern/foreground-background-separation|前后台分离与异步记忆编排模式]]", "[[pattern/write-once-idempotent-tool-retry|Agent 工具调用超时与 Write-Once 幂等重试模式]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# ADR：Voice Agent 采用前后台分离架构并强制写工具 Write-Once

> **决策状态**：`Accepted` ｜ **领域**：`AI Agent 与多模态系统` ｜ **依据来源**：17 份

## 背景与约束 (Context)

语音会议助手既要求自然打断与低延迟应答，又要在对话过程中持续检索记忆和执行外部任务写入。

## 核心决策 (Decision)

采用前后台分离架构：前台实时管线（Pipecat/LiveKit）保障音视频低延迟互动，后台异步流水线处理长期记忆与结构化产出，所有写操作工具强制具备幂等键与 Write-Once 保护。

## 放弃的备选方案

- 全同步单链路 ReAct 循环：工具超时直接拖垮语音交互体验，且自动重试易导致重复写入。

## 权衡取舍与代价 (Trade-offs)

- 前后台状态同步与可观测性埋点设计更复杂，需要全链路 traceId 串联。

## 何时重新评估 (Revisit Conditions)

- 当原生端到端语音模型支持极低延迟内置可靠事务工具调用时，可重新评估简化编排层。

## 关联知识节点

- [[concept/voice-agent|Voice Agent 与实时语音架构]]
- [[concept/pipecat-and-realtime-pipeline|Pipecat、LiveKit 与实时音视频 Pipeline]]
- [[concept/foreground-background-memory|前后台分离与 Agent 长期记忆管理]]
- [[pattern/foreground-background-separation|前后台分离与异步记忆编排模式]]
- [[pattern/write-once-idempotent-tool-retry|Agent 工具调用超时与 Write-Once 幂等重试模式]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `aster:voice-agent-practice-03-background-memory` | Voice Agent 实践与落地（三）：前后台分离与记忆管理 | `aster_post` | `2026-11-15` |
| `aster:mina-agent-architecture` | Mina Agent 架构设计 · 从多路输入流到可控输出流 | `aster_post` | `2026-12-14` |
| `aster:voice-agent-practice-02-realtime-pipeline` | Voice Agent 实践与落地（二）：从唤醒到多轮对话，拆解实时语音链路 | `aster_post` | `2026-11-14` |
| `aster:voice-agent-practice-04-testing-and-evaluation` | Voice Agent 实践与落地（五）：让 AI 当测试用户，给语音 Agent 跑评测 | `aster_post` | `2026-11-23` |
| `aster:voice-agent-practice-01-model-integration` | Voice Agent 实践与落地（一）——模型接入 | `aster_post` | `2026-10-19` |
| `aster:voice-agent-practice-04-write-once` | Voice Agent 实践与落地（四）：工具调用超时，怎样重试才不会重复写入？ | `aster_post` | `2026-11-22` |
| `aster:voice-ai-and-voice-agents-primer-zh` | Voice AI 与 Voice Agent：图解入门指南（译） | `aster_post` | `2026-12-01` |
| `aster:mina-meeting-video` | 用 Codex 做了一段 Mina 演示视频 | `aster_post` | `2026-11-12` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
