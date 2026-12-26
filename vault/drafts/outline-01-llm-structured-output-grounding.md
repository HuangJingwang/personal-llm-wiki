---
okf_version: "0.2"
type: "Draft"
id: "draft/outline-01-llm-structured-output-grounding"
slug: "outline-01-llm-structured-output-grounding"
title: "写作大纲 #1：strict json_schema 不是银弹：LLM 结构化输出容错与确定性 Grounding 实践"
description: "业务端需要稳定可消费的结构化 JSON 与可核验的引用来源，但线上网关可能忽略 strict json_schema 返回 200 invalid_json、输出被 max_tokens 截断或带入未转义引号；而用后置正则充当语义裁判又会误杀合法口语概括。"
domain: "ai-agent"
tags: ["博客大纲", "practical-tech-writing", "ai-agent", "空白高优选题"]
status: "draft"
confidence: "high"
sources_count: 4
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
  - source_id: "git-cluster:llm-structured-output-and-grounding"
    title: "高频工程主题：LLM 结构化输出容错、自愈重试与确定性 Grounding"
    date: "2026-12-25"
    kind: "git_theme_cluster"
  - source_id: "inbox:2026-12-25-structured-output-notes"
    title: "工程随笔：LLM 结构化输出容错与确定性 Grounding 备忘"
    date: "2026-12-25"
    kind: "inbox_note"
links: ["[[draft/blog-topic-pool|个人博客高复利选题池]]", "[[concept/llm-structured-output-grounding]]", "[[pattern/llm-structured-output-resilience]]", "[[decision/adr-deterministic-grounding-over-post-regex]]"]
---

# 写作大纲 #1：strict json_schema 不是银弹：LLM 结构化输出容错与确定性 Grounding 实践

> **选题定位**：`空白高优选题` ｜ **机会分**：`97.0` ｜ **推荐结构**：`业务实战 / 方案演进` ｜ **文风基线**：`practical-tech-writing`（问题驱动 · 直接陈述 · 证据与边界先行）

## 标题备选

1. 开了 strict json_schema 还是解析失败：生产级 LLM 结构化输出容错与 Grounding 拆解
2. 从后置正则拦截到确定性 Grounding：会议 AI 结构化产出的演进复盘
3. LLM 输出 200 invalid_json 怎么办？拆解降级回退、截断拆分与条目级优雅裁剪

## 读者阅读路径（动笔工作笔记）

- **读者已知**：读者熟悉 OpenAI/兼容网关的 JSON Mode 或 Structured Outputs，写过基础 Prompt 与 JSON 解析。
- **当前缺少的理解**：在多模型网关与长上下文生产链路里，strict schema 失效、超长截断、引号转义与后置正则误杀的真实机制与分层应对边界。
- **读完能作出的判断**：读完能区分协议层修复、条目级优雅降级与确定性 Grounding 三层职责，不再靠堆正则修补模型输出。

## 核心矛盾与写作边界

业务端需要稳定可消费的结构化 JSON 与可核验的引用来源，但线上网关可能忽略 strict json_schema 返回 200 invalid_json、输出被 max_tokens 截断或带入未转义引号；而用后置正则充当语义裁判又会误杀合法口语概括。

### 与已发布 Aster 文章的分工（防重复）

- 已发布：`2026-09-17` 《从 RAG 到 OKF 0.2：让会议助手用对知识（上）》——本篇只衔接结论，不重复基础铺垫。
- 已发布：`2026-09-17` 《从 RAG 到 OKF 0.2：让会议助手用对知识（中）》——本篇只衔接结论，不重复基础铺垫。
- 已发布：`2026-09-17` 《从 RAG 到 OKF 0.2：让会议助手用对知识（下）》——本篇只衔接结论，不重复基础铺垫。
- 已发布：`2026-05-30` 《【AI会议纪要实践】mapReduce、RAG 与结构化输出》——本篇只衔接结论，不重复基础铺垫。

## 分章节论证骨架

### 1. 问题现场：开了 strict json_schema，为什么还会拿到坏 JSON
- **核心推进**：以同一笔会后成果请求贯穿全文，拆解 HTTP 200 invalid_json、字符串内逗号引号未转义、Markdown 反斜杠与输出截断四类真实失败形态。
- **素材与真实性核查**：素材来自近期高频提交与随笔；动笔前补充脱敏后的代表性失败载荷样本（不含业务原话）。

### 2. 协议层防线：降级回退、定向修复与单次带反馈自愈重试
- **核心推进**：说明如何在不无限放大延迟的前提下，先做确定性语法修复（引号/反斜杠），失败后再降级 schema 执行上限为 1 次的带错重试，并对超长任务按长度拆分。
- **素材与真实性核查**：需明确重试上限=1 的延迟边界，以及“什么时候该重试、什么时候直接降级”的判定条件。

### 3. 为什么要删掉后置正则语义裁判，改做条目级优雅裁剪
- **核心推进**：解释后置正则校验决议词、条件词和伪置信度门禁为何会导致高误杀率与维护熵增；展示单条瑕疵改做条目级裁剪 + 软告警的收益与代价。
- **素材与真实性核查**：对照改前与改后的误拦截案例结构；未补跑全量对比统计前，不写精确百分比提升。

### 4. 确定性 Grounding：把来源引用和证据校验做成可回溯结构
- **核心推进**：沿同一笔成果记录说明如何绑定显式引用标识（如 visualFrameIds、原话数字等价校验），同时把原始引用 ID 隔离在正文展示之外。
- **素材与真实性核查**：串联下一篇自动化 Evals：放松正则硬拦后，质量回归交由离线评测集兜底。

## 可复用配图与架构图规划

- 图 1（baoyu-infographic / craft-handmade）：《LLM 结构化输出四层容错管线》——要素：LLM 响应 → 语法定向修复 → strict schema 降级单次纠偏 → 长度拆分与条目级裁剪 → 确定性 Grounding 校验 → 结构化落盘。
- 图 2（对比矩阵图）：《后置正则语义裁判 vs 确定性 Grounding + 条目级降级》——维度：误杀风险、维护成本、可解释性、回归依赖。

## 动笔前真实性与去 AI 味自查（practical-tech-writing）

- [ ] 正文保持直接陈述，不用连续设问或反问串联技术说明
- [ ] 所有脱敏案例用通用工程对象还原，不带入内网地址、私有表名或敏感凭证
- [ ] 凡涉及耗时、拦截率或资源对比，必须先补齐可复现口径再写具体数字
- [ ] 明确标注已有实现、局部验证与待补实验之间的边界

## 关联 Wiki 知识卡片

- [[draft/blog-topic-pool|个人博客高复利选题池]]
- [[concept/llm-structured-output-grounding]]
- [[pattern/llm-structured-output-resilience]]
- [[decision/adr-deterministic-grounding-over-post-regex]]

## 脱敏素材溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `git:ai-meeting-assistant:30d` | ai-meeting-assistant 近 30d 工程演进主题 | `git_theme_30d` | `2026-12-27` |
| `git:ai-meeting-assistant:7d` | ai-meeting-assistant 近 7d 工程演进主题 | `git_theme_7d` | `2026-12-27` |
| `git-cluster:llm-structured-output-and-grounding` | 高频工程主题：LLM 结构化输出容错、自愈重试与确定性 Grounding | `git_theme_cluster` | `2026-12-25` |
| `inbox:2026-12-25-structured-output-notes` | 工程随笔：LLM 结构化输出容错与确定性 Grounding 备忘 | `inbox_note` | `2026-12-25` |
