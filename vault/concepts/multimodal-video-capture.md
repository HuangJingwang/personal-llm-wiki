---
okf_version: "0.2"
type: "Concept"
id: "concept/multimodal-video-capture"
slug: "multimodal-video-capture"
title: "多模态共享屏幕视频采集与视觉理解"
description: "面向 AI 会议助手的共享屏幕采集策略：告别死板定时截图，结合帧变化检测、滚动稳定检测（scroll settle）、字幕遮罩与关键帧配图选配。"
domain: "ai-agent"
tags: ["多模态", "视频采集", "共享屏幕", "RTC", "Vision"]
status: "active"
confidence: "high"
sources_count: 3
source_latest_at: "2026-12-27"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "git-cluster:multimodal-vision-and-screen-capture"
    title: "高频工程主题：多模态共享屏幕视觉采集、防抖与代表性配图选配"
    date: "2026-12-22"
    kind: "git_theme_cluster"
  - source_id: "aster:video-collector-architecture"
    title: "AI 会议探索-让 Mina 看懂共享屏幕，定时截个图不就行了？"
    date: "2026-12-22"
    kind: "aster_post"
  - source_id: "aster:mina-meeting-video"
    title: "用 Codex 做了一段 Mina 演示视频"
    date: "2026-11-12"
    kind: "aster_post"
links: ["[[concept/voice-agent|Voice Agent 与实时语音架构]]", "[[concept/pipecat-and-realtime-pipeline|Pipecat、LiveKit 与实时音视频 Pipeline]]", "[[concept/llm-structured-output-grounding|LLM 结构化输出容错与确定性 Grounding]]", "[[pattern/event-driven-multimodal-screen-sampling|事件驱动的多模态共享屏幕采集与防抖抽帧模式]]", "[[decision/adr-event-driven-screen-capture|ADR：共享屏幕多模态理解采用事件驱动抽帧而非固定频率截屏]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# 多模态共享屏幕视频采集与视觉理解

> **领域**：`AI Agent 与多模态系统` ｜ **状态**：`active` ｜ **信任等级**：`high` ｜ **支撑来源**：3 份 ｜ **最近活跃**：`2026-12-27`

## 核心定义与边界

面向 AI 会议助手的共享屏幕采集策略：告别死板定时截图，结合帧变化检测、滚动稳定检测（scroll settle）、字幕遮罩与关键帧配图选配。

## 核心机制与知识骨架

- 为什么不直接使用语音助手的看屏能力
- 那我在客户端起个定时任务呢
- LiveKit Agents、Pipecat
- Screenpipe
- 这段视频怎么做出来的
- 把讨论里的约束写进方案
- 片尾还有一段办公室彩蛋

## 实践边界与关键取舍

- 真放到会议里面，还有个前提，我得能随时拿到演示人正在共享的那张图，哪怕整场会议我都不开语音助手。

## 个人认知与实践演进时间线

- `2026-11-12` **用 Codex 做了一段 Mina 演示视频** (`aster_post`) — 为公司的模块汇报会，我让 Codex 协助制作了一段 Mina 演示视频：用 AI 生成人物和对白，用 Python 绘制会议界面与运镜，再通过 FFmpeg 合成。
- `2026-12-22` **AI 会议探索-让 Mina 看懂共享屏幕，定时截个图不就行了？** (`aster_post`) — “这行延迟涨了。”话还没说完，报表就翻过去了。Mina 怎么找回刚才那一页，又怎么分清我是在画圈，还是改了圈里的数字？
- `2026-12-22` **高频工程主题：多模态共享屏幕视觉采集、防抖与代表性配图选配** (`git_theme_cluster`) — 近 30 天高频工程主题「多模态共享屏幕视觉采集、防抖与代表性配图选配」，累计 4 次有效提交（近 7 天 3 次）。

## 双向关联网络

### 关联工程模式与反模式

- [[pattern/event-driven-multimodal-screen-sampling|事件驱动的多模态共享屏幕采集与防抖抽帧模式]]

### 关联架构决策（ADR）

- [[decision/adr-event-driven-screen-capture|ADR：共享屏幕多模态理解采用事件驱动抽帧而非固定频率截屏]]

### 相邻概念节点

- [[concept/voice-agent|Voice Agent 与实时语音架构]]
- [[concept/pipecat-and-realtime-pipeline|Pipecat、LiveKit 与实时音视频 Pipeline]]
- [[concept/llm-structured-output-grounding|LLM 结构化输出容错与确定性 Grounding]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `git-cluster:multimodal-vision-and-screen-capture` | 高频工程主题：多模态共享屏幕视觉采集、防抖与代表性配图选配 | `git_theme_cluster` | `2026-12-22` |
| `aster:video-collector-architecture` | AI 会议探索-让 Mina 看懂共享屏幕，定时截个图不就行了？ | `aster_post` | `2026-12-22` |
| `aster:mina-meeting-video` | 用 Codex 做了一段 Mina 演示视频 | `aster_post` | `2026-11-12` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
