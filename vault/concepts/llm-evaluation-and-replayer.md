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
sources_count: 9
source_latest_at: "2026-12-27"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "git-cluster:ai-evals-and-virtual-replayer"
    title: "高频工程主题：AI 系统自动化评测体系（Datasets / Graders / Judges / Replayer）"
    date: "2026-12-27"
    kind: "git_theme_cluster"
  - source_id: "git:ai-meeting-assistant:7d"
    title: "ai-meeting-assistant 近 7d 工程演进主题"
    date: "2026-12-27"
    kind: "git_theme_7d"
  - source_id: "aster:voice-agent-practice-04-testing-and-evaluation"
    title: "Voice Agent 实践与落地（五）：让 AI 当测试用户，给语音 Agent 跑评测"
    date: "2026-11-23"
    kind: "aster_post"
  - source_id: "git:ai-meeting-assistant:30d"
    title: "ai-meeting-assistant 近 30d 工程演进主题"
    date: "2026-12-27"
    kind: "git_theme_30d"
  - source_id: "inbox:2026-12-25-structured-output-notes"
    title: "工程随笔：LLM 结构化输出容错与确定性 Grounding 备忘"
    date: "2026-12-25"
    kind: "inbox_note"
  - source_id: "aster:voice-model-comparison-202610"
    title: "2026 年 10 月 Voice 模型对比"
    date: "2026-11-01"
    kind: "aster_post"
links: ["[[concept/voice-agent|Voice Agent 与实时语音架构]]", "[[concept/llm-structured-output-grounding|LLM 结构化输出容错与确定性 Grounding]]", "[[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]", "[[pattern/llm-structured-output-resilience|LLM 结构化输出容错、条目级降级与确定性 Grounding]]", "[[decision/adr-deterministic-grounding-over-post-regex|ADR：移除后置正则语义裁判，转向确定性 Grounding 与自动化 Evals]]"]
---

# LLM & Voice Agent 自动化评测体系

> **领域**：`自动化测试、Evals 与质量门禁` ｜ **信任等级**：`high` ｜ **支撑来源**：9 份 ｜ **最近活跃**：`2026-12-27`

## 核心定义与边界

让 AI 当测试用户并构建包含数据集（Datasets）、确定性评分器（Graders）、裁判模型（Judges）与虚拟回放器（Virtual Replayer）的闭环评测。

## 核心机制与知识骨架

- 代表性演进记录（仅脱敏主题）
- LLM 结构化输出容错、自愈重试与确定性 Grounding（22 次提交）
- AI 系统自动化评测体系（Datasets / Graders / Judges / Replayer）（5 次提交）
- 多模态共享屏幕视觉采集、防抖与代表性配图选配（5 次提交）
- 通用工程重构与日常迭代（5 次提交）
- 给模拟用户一张任务卡
- “改好了”，到底改了哪一项
- 把这通失败留下来
- 只看聊天记录，会漏掉什么？
- 通用工程重构与日常迭代（48 次提交）

## 实践边界与关键取舍

- 2026-12-22 fix(core): 归一化会后成果后置时序词核验避免口语概括误报 unsupported_condition
- 新版助手少问了一句也能通过，前提是改对了对象。
- 2. 长度截断拆分与条目级裁剪：整包超长时按块拆分；单条语义或证据瑕疵采用条目级裁剪与软告警，避免“一粒老鼠屎坏了一锅汤”。
- 3. 移除后置正则语义裁判，转向确定性 Grounding + 离线 Evals：与其用脆弱正则去猜模型意图，不如明确引用边界（如 visualFrameIds、原话字面约束），再把回归验证交给包含 datasets、graders、judges 和 virtual replayer 的自动化评测体系。
- StepAudio 3 Realtime 的取舍又不一样。

## 个人认知与实践演进时间线

- `2026-11-15` **2026 年 11 月 Voice 模型对比（11.01—11.15）** (`aster_post`) — 复核 47 个模型配置与 30 个真人评测条目，记录 Higgs Duplex、Sophon 及接口更新，并区分分数精度变化与真实涨跌。
- `2026-11-23` **Voice Agent 实践与落地（五）：让 AI 当测试用户，给语音 Agent 跑评测** (`aster_post`) — 用 AI 模拟用户和语音助手多轮对话，读回业务记录验工具结果，再把失败对话固化为回归用例。结合开源实现讲解语音打断、并发压测和 Mina 的测试实践。
- `2026-11-29` **2026 年 11 月 Voice 模型对比（11.16—11.29）** (`aster_post`) — 对照 46 个模型配置与 32 个 Arena 条目，记录 Elo 变化、Phonic 1.1 的任务与延迟取舍，以及 GPT-Live、Qwen Live 的会话计费。
- `2026-12-13` **2026 年 12 月 Voice 模型对比（11.30—12.13）** (`aster_post`) — 对比 49 个 Voice 模型条目：Gemini 4 Live 的延迟与成本、全双工自测，以及 AA 和 Cekura 评分口径调整。
- `2026-12-25` **工程随笔：LLM 结构化输出容错与确定性 Grounding 备忘** (`inbox_note`) — 在会议理解、阶段纪要与会后成果生成链路里，哪怕开启了 strict `json_schema`，上游模型网关仍然可能返回 HTTP 200 但正文是无效 JSON、字符串内未转义引号、或者因为输出超长被直接截断。
- `2026-12-27` **高频工程主题：AI 系统自动化评测体系（Datasets / Graders / Judges / Replayer）** (`git_theme_cluster`) — 近 30 天高频工程主题「AI 系统自动化评测体系（Datasets / Graders / Judges / Replayer）」，累计 6 次有效提交（近 7 天 5 次）。
- `2026-12-27` **ai-meeting-assistant 近 30d 工程演进主题** (`git_theme_30d`) — ai-meeting-assistant 近 30d 共聚合 109 条工程主题提交，覆盖 7 个技术方向。
- `2026-12-27` **ai-meeting-assistant 近 7d 工程演进主题** (`git_theme_7d`) — ai-meeting-assistant 近 7d 共聚合 40 条工程主题提交，覆盖 6 个技术方向。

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
| `git:ai-meeting-assistant:7d` | ai-meeting-assistant 近 7d 工程演进主题 | `git_theme_7d` | `2026-12-27` |
| `aster:voice-agent-practice-04-testing-and-evaluation` | Voice Agent 实践与落地（五）：让 AI 当测试用户，给语音 Agent 跑评测 | `aster_post` | `2026-11-23` |
| `git:ai-meeting-assistant:30d` | ai-meeting-assistant 近 30d 工程演进主题 | `git_theme_30d` | `2026-12-27` |
| `inbox:2026-12-25-structured-output-notes` | 工程随笔：LLM 结构化输出容错与确定性 Grounding 备忘 | `inbox_note` | `2026-12-25` |
| `aster:voice-model-comparison-202610` | 2026 年 10 月 Voice 模型对比 | `aster_post` | `2026-11-01` |
| `aster:voice-model-comparison-20261115` | 2026 年 11 月 Voice 模型对比（11.01—11.15） | `aster_post` | `2026-11-15` |
| `aster:voice-model-comparison-20261129` | 2026 年 11 月 Voice 模型对比（11.16—11.29） | `aster_post` | `2026-11-29` |
| `aster:voice-model-comparison-20261213` | 2026 年 12 月 Voice 模型对比（11.30—12.13） | `aster_post` | `2026-12-13` |
