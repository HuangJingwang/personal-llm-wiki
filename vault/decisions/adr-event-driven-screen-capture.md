---
okf_version: "0.2"
type: "Decision"
id: "decision/adr-event-driven-screen-capture"
slug: "adr-event-driven-screen-capture"
title: "ADR：共享屏幕多模态理解采用事件驱动抽帧而非固定频率截屏"
description: "通过画面差分、字幕遮罩与滚动稳定检测精准捕捉有效帧，平衡视觉理解完整度与多模态推理成本。"
domain: "ai-agent"
tags: ["ADR", "架构决策", "ai-agent"]
status: "accepted"
confidence: "high"
sources_count: 2
source_latest_at: "2026-12-27"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "aster:video-collector-architecture"
    title: "AI 会议探索-让 Mina 看懂共享屏幕，定时截个图不就行了？"
    date: "2026-12-22"
    kind: "aster_post"
  - source_id: "git-cluster:multimodal-vision-and-screen-capture"
    title: "高频工程主题：多模态共享屏幕视觉采集、防抖与代表性配图选配"
    date: "2026-12-22"
    kind: "git_theme_cluster"
links: ["[[concept/multimodal-video-capture|多模态共享屏幕视频采集与视觉理解]]", "[[concept/voice-agent|Voice Agent 与实时语音架构]]", "[[pattern/event-driven-multimodal-screen-sampling|事件驱动的多模态共享屏幕采集与防抖抽帧模式]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# ADR：共享屏幕多模态理解采用事件驱动抽帧而非固定频率截屏

> **决策状态**：`Accepted` ｜ **领域**：`AI Agent 与多模态系统` ｜ **依据来源**：2 份

## 背景与约束 (Context)

会议共享屏幕大部分时间画面静止或处于快速翻页/滚动状态，定时截屏既浪费视觉模型费用又引入大量无效噪声帧。

## 核心决策 (Decision)

引入事件驱动的多阶段视频采集器：先做区域遮罩与变化检测，再等待滚动稳定（scroll settle）捕获清晰关键帧，并将图像上传超时与主推理链路解耦。

## 放弃的备选方案

- 固定每秒截屏送 VLM：成本随会议时长线性飙升，且高比例为重复帧或模糊过渡帧。

## 权衡取舍与代价 (Trade-offs)

- 增加了采集端变化检测与状态判定复杂度，需要针对代码、PPT、白板做阈值调优。

## 何时重新评估 (Revisit Conditions)

- 若未来原生实时视频理解模型推理成本下降一个数量级且自带帧去重，可简化前置抽帧层。

## 关联知识节点

- [[concept/multimodal-video-capture|多模态共享屏幕视频采集与视觉理解]]
- [[concept/voice-agent|Voice Agent 与实时语音架构]]
- [[pattern/event-driven-multimodal-screen-sampling|事件驱动的多模态共享屏幕采集与防抖抽帧模式]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `aster:video-collector-architecture` | AI 会议探索-让 Mina 看懂共享屏幕，定时截个图不就行了？ | `aster_post` | `2026-12-22` |
| `git-cluster:multimodal-vision-and-screen-capture` | 高频工程主题：多模态共享屏幕视觉采集、防抖与代表性配图选配 | `git_theme_cluster` | `2026-12-22` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
