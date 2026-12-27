---
okf_version: "0.2"
type: "Concept"
id: "concept/voice-agent"
slug: "voice-agent"
title: "Voice Agent 与实时语音架构"
description: "面向会议与实时对话的语音 Agent 架构，涵盖模型接入路线、端到端与级联链路、唤醒打断、前后台分离和模型评测。"
domain: "ai-agent"
tags: ["Voice Agent", "Voice AI", "实时语音", "Mina"]
status: "active"
confidence: "high"
sources_count: 16
source_latest_at: "2026-12-27"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "aster:voice-agent-practice-02-realtime-pipeline"
    title: "Voice Agent 实践与落地（二）：从唤醒到多轮对话，拆解实时语音链路"
    date: "2026-11-14"
    kind: "aster_post"
  - source_id: "git-cluster:voice-agent-and-realtime-pipeline"
    title: "高频工程主题：Voice Agent 实时语音链路与模型演进"
    date: "2026-12-27"
    kind: "git_theme_cluster"
  - source_id: "aster:voice-ai-and-voice-agents-primer-zh"
    title: "Voice AI 与 Voice Agent：图解入门指南（译）"
    date: "2026-12-01"
    kind: "aster_post"
  - source_id: "aster:mina-agent-architecture"
    title: "Mina Agent 架构设计 · 从多路输入流到可控输出流"
    date: "2026-12-14"
    kind: "aster_post"
  - source_id: "aster:mina-meeting-video"
    title: "用 Codex 做了一段 Mina 演示视频"
    date: "2026-11-12"
    kind: "aster_post"
  - source_id: "aster:voice-agent-practice-01-model-integration"
    title: "Voice Agent 实践与落地（一）——模型接入"
    date: "2026-10-19"
    kind: "aster_post"
  - source_id: "aster:voice-agent-practice-04-testing-and-evaluation"
    title: "Voice Agent 实践与落地（五）：让 AI 当测试用户，给语音 Agent 跑评测"
    date: "2026-11-23"
    kind: "aster_post"
  - source_id: "aster:video-collector-architecture"
    title: "AI 会议探索-让 Mina 看懂共享屏幕，定时截个图不就行了？"
    date: "2026-12-22"
    kind: "aster_post"
  - source_id: "aster:voice-agent-practice-03-background-memory"
    title: "Voice Agent 实践与落地（三）：前后台分离与记忆管理"
    date: "2026-11-15"
    kind: "aster_post"
  - source_id: "aster:voice-model-comparison-202610"
    title: "2026 年 10 月 Voice 模型对比"
    date: "2026-11-01"
    kind: "aster_post"
  - source_id: "aster:voice-model-comparison-20261129"
    title: "2026 年 11 月 Voice 模型对比（11.16—11.29）"
    date: "2026-11-29"
    kind: "aster_post"
  - source_id: "aster:voice-agent-practice-04-write-once"
    title: "Voice Agent 实践与落地（四）：工具调用超时，怎样重试才不会重复写入？"
    date: "2026-11-22"
    kind: "aster_post"
links: ["[[concept/pipecat-and-realtime-pipeline|Pipecat、LiveKit 与实时音视频 Pipeline]]", "[[concept/llm-evaluation-and-replayer|LLM & Voice Agent 自动化评测体系]]", "[[concept/multimodal-video-capture|多模态共享屏幕视频采集与视觉理解]]", "[[concept/foreground-background-memory|前后台分离与 Agent 长期记忆管理]]", "[[pattern/foreground-background-separation|前后台分离与异步记忆编排模式]]", "[[pattern/write-once-idempotent-tool-retry|Agent 工具调用超时与 Write-Once 幂等重试模式]]", "[[pattern/event-driven-multimodal-screen-sampling|事件驱动的多模态共享屏幕采集与防抖抽帧模式]]", "[[decision/adr-foreground-background-voice-architecture|ADR：Voice Agent 采用前后台分离架构并强制写工具 Write-Once]]", "[[decision/adr-event-driven-screen-capture|ADR：共享屏幕多模态理解采用事件驱动抽帧而非固定频率截屏]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# Voice Agent 与实时语音架构

> **领域**：`AI Agent 与多模态系统` ｜ **状态**：`active` ｜ **信任等级**：`high` ｜ **支撑来源**：16 份 ｜ **最近活跃**：`2026-12-27`

## 核心定义与边界

面向会议与实时对话的语音 Agent 架构，涵盖模型接入路线、端到端与级联链路、唤醒打断、前后台分离和模型评测。

## 核心机制与知识骨架

- 唤醒：先确认这句话是在叫助手
- 唤醒时，首句往往已经开始了
- 会话准备：让后续输入有明确的归属
- 音频输入：边说边传，避免在队列里等
- 2026 年的对话式 Voice AI
- Voice AI 涉及的远不止“语音”
- 跟上模型发布的节奏
- 对话式 AI 的基本循环
- 01 核心场景与首期边界
- 02 会议的输入流与输出流

## 实践边界与关键取舍

- 检测器确认命中需要时间，这期间的“查一下”也必须保留下来。
- 这组数据说明了该评测下的准确率与计算成本取舍；当前版本的比较需要另做同条件测试。
- Voice Agent 尤其在意延迟，因此我们经常不得不做取舍：选择能力稍弱、但首 token 延迟足够低的模型。
- 这要求模型在输出音频之外，还生成词级时间戳元数据，而且这些元数据中的词语必须能准确对应到原始输入文本。
- 截图可帮助找目标，提交前必须定位到实际文档对象。
- AI 生成的总结和答复保留生成标记，避免下一轮将它们当成独立证据。

## 个人认知与实践演进时间线

- `2026-11-23` **Voice Agent 实践与落地（五）：让 AI 当测试用户，给语音 Agent 跑评测** (`aster_post`) — 用 AI 模拟用户和语音助手多轮对话，读回业务记录验工具结果，再把失败对话固化为回归用例。结合开源实现讲解语音打断、并发压测和 Mina 的测试实践。
- `2026-11-29` **2026 年 11 月 Voice 模型对比（11.16—11.29）** (`aster_post`) — 对照 46 个模型配置与 32 个 Arena 条目，记录 Elo 变化、Phonic 1.1 的任务与延迟取舍，以及 GPT-Live、Qwen Live 的会话计费。
- `2026-12-01` **Voice AI 与 Voice Agent：图解入门指南（译）** (`aster_post`) — 译自 Pipecat 社区的 Voice AI 图解指南，完整介绍模型选型、音频与网络、轮次检测、打断、工具调用、评测和部署，保留全部 26 张原图。
- `2026-12-13` **2026 年 12 月 Voice 模型对比（11.30—12.13）** (`aster_post`) — 对比 49 个 Voice 模型条目：Gemini 4 Live 的延迟与成本、全双工自测，以及 AA 和 Cekura 评分口径调整。
- `2026-12-14` **Mina Agent 架构设计 · 从多路输入流到可控输出流** (`aster_post`) — 会上有人临时改了交付日期，字幕、总结和任务卡该怎么跟着变？这份设计讨论 Mina 如何追溯发言、更新提案，并在人工确认后写入业务系统。
- `2026-12-22` **AI 会议探索-让 Mina 看懂共享屏幕，定时截个图不就行了？** (`aster_post`) — “这行延迟涨了。”话还没说完，报表就翻过去了。Mina 怎么找回刚才那一页，又怎么分清我是在画圈，还是改了圈里的数字？
- `2026-12-27` **2026 年 12 月 Voice 模型对比（12.14—12.27）** (`aster_post`) — 对比 57 个 Voice 模型条目与 Cekura 真实通话基准：Gemini Live Duplex 1、GPT-Live-1.2、Muse、Inkling、Fish Audio Realtime1-Mini 与长停
- `2026-12-27` **高频工程主题：Voice Agent 实时语音链路与模型演进** (`git_theme_cluster`) — 近 30 天高频工程主题「Voice Agent 实时语音链路与模型演进」，累计 34 次有效提交（近 7 天 9 次）。

## 双向关联网络

### 关联工程模式与反模式

- [[pattern/foreground-background-separation|前后台分离与异步记忆编排模式]]
- [[pattern/write-once-idempotent-tool-retry|Agent 工具调用超时与 Write-Once 幂等重试模式]]
- [[pattern/event-driven-multimodal-screen-sampling|事件驱动的多模态共享屏幕采集与防抖抽帧模式]]

### 关联架构决策（ADR）

- [[decision/adr-foreground-background-voice-architecture|ADR：Voice Agent 采用前后台分离架构并强制写工具 Write-Once]]
- [[decision/adr-event-driven-screen-capture|ADR：共享屏幕多模态理解采用事件驱动抽帧而非固定频率截屏]]

### 相邻概念节点

- [[concept/pipecat-and-realtime-pipeline|Pipecat、LiveKit 与实时音视频 Pipeline]]
- [[concept/llm-evaluation-and-replayer|LLM & Voice Agent 自动化评测体系]]
- [[concept/multimodal-video-capture|多模态共享屏幕视频采集与视觉理解]]
- [[concept/foreground-background-memory|前后台分离与 Agent 长期记忆管理]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `aster:voice-agent-practice-02-realtime-pipeline` | Voice Agent 实践与落地（二）：从唤醒到多轮对话，拆解实时语音链路 | `aster_post` | `2026-11-14` |
| `git-cluster:voice-agent-and-realtime-pipeline` | 高频工程主题：Voice Agent 实时语音链路与模型演进 | `git_theme_cluster` | `2026-12-27` |
| `aster:voice-ai-and-voice-agents-primer-zh` | Voice AI 与 Voice Agent：图解入门指南（译） | `aster_post` | `2026-12-01` |
| `aster:mina-agent-architecture` | Mina Agent 架构设计 · 从多路输入流到可控输出流 | `aster_post` | `2026-12-14` |
| `aster:mina-meeting-video` | 用 Codex 做了一段 Mina 演示视频 | `aster_post` | `2026-11-12` |
| `aster:voice-agent-practice-01-model-integration` | Voice Agent 实践与落地（一）——模型接入 | `aster_post` | `2026-10-19` |
| `aster:voice-agent-practice-04-testing-and-evaluation` | Voice Agent 实践与落地（五）：让 AI 当测试用户，给语音 Agent 跑评测 | `aster_post` | `2026-11-23` |
| `aster:video-collector-architecture` | AI 会议探索-让 Mina 看懂共享屏幕，定时截个图不就行了？ | `aster_post` | `2026-12-22` |
| `aster:voice-agent-practice-03-background-memory` | Voice Agent 实践与落地（三）：前后台分离与记忆管理 | `aster_post` | `2026-11-15` |
| `aster:voice-model-comparison-202610` | 2026 年 10 月 Voice 模型对比 | `aster_post` | `2026-11-01` |
| `aster:voice-model-comparison-20261129` | 2026 年 11 月 Voice 模型对比（11.16—11.29） | `aster_post` | `2026-11-29` |
| `aster:voice-agent-practice-04-write-once` | Voice Agent 实践与落地（四）：工具调用超时，怎样重试才不会重复写入？ | `aster_post` | `2026-11-22` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
