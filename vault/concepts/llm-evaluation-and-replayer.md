---
okf_version: "0.2"
type: "Concept"
id: "concept/llm-evaluation-and-replayer"
slug: "llm-evaluation-and-replayer"
title: "LLM & Voice Agent 自动化评测体系"
description: "让 AI 当测试用户并构建包含数据集（Datasets）、确定性评分器（Graders）、裁判模型（Judges）与虚拟回放器（Virtual Replayer）的闭环评测。"
domain: "testing-qa"
tags: ["AI 评测", "Evals", "Virtual Replayer", "自动化测试"]
status: "active"
confidence: "high"
sources_count: 8
source_latest_at: "2026-12-27"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "git-cluster:ai-evals-and-virtual-replayer"
    title: "高频工程主题：AI 系统自动化评测体系（Datasets / Graders / Judges / Replayer）"
    date: "2026-12-27"
    kind: "git_theme_cluster"
  - source_id: "aster:voice-agent-practice-04-testing-and-evaluation"
    title: "Voice Agent 实践与落地（五）：让 AI 当测试用户，给语音 Agent 跑评测"
    date: "2026-11-23"
    kind: "aster_post"
  - source_id: "aster:voice-model-comparison-202610"
    title: "2026 年 10 月 Voice 模型对比"
    date: "2026-11-01"
    kind: "aster_post"
  - source_id: "aster:voice-model-comparison-20261115"
    title: "2026 年 11 月 Voice 模型对比（11.01—11.15）"
    date: "2026-11-15"
    kind: "aster_post"
  - source_id: "aster:voice-model-comparison-20261129"
    title: "2026 年 11 月 Voice 模型对比（11.16—11.29）"
    date: "2026-11-29"
    kind: "aster_post"
  - source_id: "aster:voice-model-comparison-20261213"
    title: "2026 年 12 月 Voice 模型对比（11.30—12.13）"
    date: "2026-12-13"
    kind: "aster_post"
  - source_id: "aster:voice-model-comparison-20261227"
    title: "2026 年 12 月 Voice 模型对比（12.14—12.27）"
    date: "2026-12-27"
    kind: "aster_post"
  - source_id: "inbox:2026-12-25-structured-output-notes"
    title: "工程随笔：LLM 结构化输出容错与确定性 Grounding 备忘"
    date: "2026-12-25"
    kind: "inbox_note"
links: ["[[concept/voice-agent|Voice Agent 与实时语音架构]]", "[[concept/llm-structured-output-grounding|LLM 结构化输出容错与确定性 Grounding]]", "[[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]", "[[pattern/llm-structured-output-resilience|LLM 结构化输出容错、条目级降级与确定性 Grounding]]", "[[decision/adr-deterministic-grounding-over-post-regex|ADR：移除后置正则语义裁判，转向确定性 Grounding 与自动化 Evals]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# LLM & Voice Agent 自动化评测体系

> **领域**：`自动化测试、Evals 与质量门禁` ｜ **状态**：`active` ｜ **信任等级**：`high` ｜ **支撑来源**：8 份 ｜ **最近活跃**：`2026-12-27`

## 核心定义与边界

让 AI 当测试用户并构建包含数据集（Datasets）、确定性评分器（Graders）、裁判模型（Judges）与虚拟回放器（Virtual Replayer）的闭环评测。

## 核心机制与知识骨架

- 给模拟用户一张任务卡
- “改好了”，到底改了哪一项
- 把这通失败留下来
- 只看聊天记录，会漏掉什么？
- 任务做得好，还要看回复有多快
- 推理档位要单独比较
- 真人通话里，排名会变
- 接话快，不代表打断时停得快
- 同模型较上期变化
- 新增观察：Higgs Realtime Duplex

## 实践边界与关键取舍

- 新版助手少问了一句也能通过，前提是改对了对象。
- StepAudio 3 Realtime 的取舍又不一样。
- 本期变化集中在任务评测换版、新模型的速度取舍，以及 Live 接口计费。
- 页面同时更新了推理服务与并发说明，两期缺少可严格对应的硬件、引擎版本和测量边界，因此暂不计算降幅。
- 主要收益是首音缩短，代价是测试成本增加。

## 个人认知与实践演进时间线

- `2026-11-01` **2026 年 10 月 Voice 模型对比** (`aster_post`) — 从任务完成率、首音、成本和真人偏好出发，比较语音模型与推理档位的取舍，再看接话、打断和中文评测还缺哪些数据。
- `2026-11-15` **2026 年 11 月 Voice 模型对比（11.01—11.15）** (`aster_post`) — 复核 47 个模型配置与 30 个真人评测条目，记录 Higgs Duplex、Sophon 及接口更新，并区分分数精度变化与真实涨跌。
- `2026-11-23` **Voice Agent 实践与落地（五）：让 AI 当测试用户，给语音 Agent 跑评测** (`aster_post`) — 用 AI 模拟用户和语音助手多轮对话，读回业务记录验工具结果，再把失败对话固化为回归用例。结合开源实现讲解语音打断、并发压测和 Mina 的测试实践。
- `2026-11-29` **2026 年 11 月 Voice 模型对比（11.16—11.29）** (`aster_post`) — 对照 46 个模型配置与 32 个 Arena 条目，记录 Elo 变化、Phonic 1.1 的任务与延迟取舍，以及 GPT-Live、Qwen Live 的会话计费。
- `2026-12-13` **2026 年 12 月 Voice 模型对比（11.30—12.13）** (`aster_post`) — 对比 49 个 Voice 模型条目：Gemini 4 Live 的延迟与成本、全双工自测，以及 AA 和 Cekura 评分口径调整。
- `2026-12-25` **工程随笔：LLM 结构化输出容错与确定性 Grounding 备忘** (`inbox_note`) — 在会议理解、阶段纪要与会后成果生成链路里，哪怕开启了 strict `json_schema`，上游模型网关仍然可能返回 HTTP 200 但正文是无效 JSON、字符串内未转义引号、或者因为输出超长被直接截断。
- `2026-12-27` **2026 年 12 月 Voice 模型对比（12.14—12.27）** (`aster_post`) — 对比 57 个 Voice 模型条目与 Cekura 真实通话基准：Gemini Live Duplex 1、GPT-Live-1.2、Muse、Inkling、Fish Audio Realtime1-Mini 与长停
- `2026-12-27` **高频工程主题：AI 系统自动化评测体系（Datasets / Graders / Judges / Replayer）** (`git_theme_cluster`) — 近 30 天高频工程主题「AI 系统自动化评测体系（Datasets / Graders / Judges / Replayer）」，累计 10 次有效提交（近 7 天 9 次）。

## 双向关联网络

### 关联工程模式与反模式

- [[pattern/llm-structured-output-resilience|LLM 结构化输出容错、条目级降级与确定性 Grounding]]

### 关联架构决策（ADR）

- [[decision/adr-deterministic-grounding-over-post-regex|ADR：移除后置正则语义裁判，转向确定性 Grounding 与自动化 Evals]]

### 相邻概念节点

- [[concept/voice-agent|Voice Agent 与实时语音架构]]
- [[concept/llm-structured-output-grounding|LLM 结构化输出容错与确定性 Grounding]]
- [[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `git-cluster:ai-evals-and-virtual-replayer` | 高频工程主题：AI 系统自动化评测体系（Datasets / Graders / Judges / Replayer） | `git_theme_cluster` | `2026-12-27` |
| `aster:voice-agent-practice-04-testing-and-evaluation` | Voice Agent 实践与落地（五）：让 AI 当测试用户，给语音 Agent 跑评测 | `aster_post` | `2026-11-23` |
| `aster:voice-model-comparison-202610` | 2026 年 10 月 Voice 模型对比 | `aster_post` | `2026-11-01` |
| `aster:voice-model-comparison-20261115` | 2026 年 11 月 Voice 模型对比（11.01—11.15） | `aster_post` | `2026-11-15` |
| `aster:voice-model-comparison-20261129` | 2026 年 11 月 Voice 模型对比（11.16—11.29） | `aster_post` | `2026-11-29` |
| `aster:voice-model-comparison-20261213` | 2026 年 12 月 Voice 模型对比（11.30—12.13） | `aster_post` | `2026-12-13` |
| `aster:voice-model-comparison-20261227` | 2026 年 12 月 Voice 模型对比（12.14—12.27） | `aster_post` | `2026-12-27` |
| `inbox:2026-12-25-structured-output-notes` | 工程随笔：LLM 结构化输出容错与确定性 Grounding 备忘 | `inbox_note` | `2026-12-25` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
