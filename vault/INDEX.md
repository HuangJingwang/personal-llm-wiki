---
okf_version: "0.2"
type: "Index"
title: "Personal OKF / LLM Wiki — 全局目录与健康巡检"
updated_at: "2026-12-27"
managed_by: "auto"
locked: false
health_score: 96
---

# Personal OKF / LLM Wiki — 全局知识目录

> **编译型 OKF 0.2 个人知识库**：所有 Markdown 卡片均为人类与 AI 共享的一等公民，支持 `[[wikilink]]` 双向跳转、人机分区保护、来源溯源（Provenance）与 SQLite FTS5 毫秒检索。

## 拓扑与安全脱敏总览

| 指标 | 数值 |
|---|---|
| 原始入库来源（已增量哈希追踪） | 110 份 |
| 脱敏清洗拦截总计 | 129 处 |
| 核心概念卡片 (`concepts/`) | 20 篇 |
| 工程模式 / 反模式卡片 (`patterns/`) | 9 篇 |
| 个人架构决策 ADR (`decisions/`) | 6 篇 |
| 双向关联边数 | 171 条 |
| Wiki Lint 健康评分 | **96 / 100** |

## 核心概念图谱 (`concepts/`)

- [[concept/voice-agent|Voice Agent 与实时语音架构]] (`ai-agent` · 16 份来源 · 最近活跃 `2026-12-27`)
- [[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]] (`testing-qa` · 10 份来源 · 最近活跃 `2026-12-27`)
- [[concept/pipecat-and-realtime-pipeline|Pipecat、LiveKit 与实时音视频 Pipeline]] (`ai-agent` · 10 份来源 · 最近活跃 `2026-12-27`)
- [[concept/ui-overlay-and-layout|前端浮层生命周期、作用域隔离与防遮挡治理]] (`frontend-ui` · 10 份来源 · 最近活跃 `2026-12-04`)
- [[concept/llm-evaluation-and-replayer|LLM & Voice Agent 自动化评测体系]] (`testing-qa` · 8 份来源 · 最近活跃 `2026-12-27`)
- [[concept/jvm-concurrency-and-zgc|Modern Java (JDK 21)、虚拟线程与分代 ZGC]] (`backend-distributed` · 8 份来源 · 最近活跃 `2026-12-07`)
- [[concept/openfga-and-rebac-auth|ReBAC 关系权限模型与 OpenFGA 实战]] (`security-auth` · 8 份来源 · 最近活跃 `2025-04-15`)
- [[concept/rag-and-okf-wiki|从 RAG 到 OKF 0.2 与编译型 LLM Wiki]] (`knowledge-architecture` · 6 份来源 · 最近活跃 `2026-12-27`)
- [[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]] (`backend-distributed` · 6 份来源 · 最近活跃 `2026-12-04`)
- [[concept/pulsar-and-event-streaming|Apache Pulsar、BookKeeper 与高性能消息队列]] (`backend-distributed` · 5 份来源 · 最近活跃 `2026-12-07`)
- [[concept/websocket-high-concurrency|WebSocket 高并发网关与消息可靠投递]] (`backend-distributed` · 4 份来源 · 最近活跃 `2026-12-27`)
- [[concept/security-and-sanitization|研发安全边界与敏感信息脱敏治理]] (`security-auth` · 4 份来源 · 最近活跃 `2026-12-16`)
- [[concept/llm-structured-output-grounding|LLM 结构化输出容错与确定性 Grounding]] (`ai-agent` · 3 份来源 · 最近活跃 `2026-12-27`)
- [[concept/multimodal-video-capture|多模态共享屏幕视频采集与视觉理解]] (`ai-agent` · 3 份来源 · 最近活跃 `2026-12-27`)
- [[concept/elasticsearch-and-search|Elasticsearch 倒排索引与检索一致性]] (`backend-distributed` · 3 份来源 · 最近活跃 `2026-12-04`)
- [[concept/foreground-background-memory|前后台分离与 Agent 长期记忆管理]] (`ai-agent` · 3 份来源 · 最近活跃 `2026-11-25`)
- [[concept/python|候选概念：Python]] (`ai-agent` · `draft` · 2 份来源 · 最近活跃 `2026-12-27`)
- [[concept/leetcode|候选概念：LeetCode]] (`general-engineering` · `draft` · 2 份来源 · 最近活跃 `2026-04-01`)
- [[concept/openai|候选概念：OpenAI]] (`ai-agent` · `draft` · 2 份来源 · 最近活跃 `2025-10-24`)
- [[concept/knowledge-publishing-and-web|候选概念：技术写作发布、可视化图解与个人知识站建设]] (`knowledge-architecture` · `draft` · 1 份来源 · 最近活跃 `2026-12-27`)

## 可复用工程模式与反模式 (`patterns/`)

- [[pattern/ui-overlay-isolation-and-anti-occlusion|浮层作用域隔离、防遮挡与孤儿菜单治理模式]] (`frontend-ui` · 10 份来源)
- [[pattern/anti-bypass-high-fidelity-testing|Anti-Bypass 防绕过与高保真端到端验证模式]] (`testing-qa` · 6 份来源)
- [[pattern/foreground-background-separation|前后台分离与异步记忆编排模式]] (`ai-agent` · 5 份来源)
- [[pattern/zero-secret-persistence-and-observability|试调零明文凭证落盘与全副本可观测性防线]] (`security-auth` · 5 份来源)
- [[pattern/websocket-resync-and-multinode-governance|WebSocket 多节点路由治理与 topicVersion 断线补偿模式]] (`backend-distributed` · 4 份来源)
- [[pattern/transaction-es-consistency-and-projection|事务内禁用 ES 读后写与跨视图投影一致校验]] (`backend-distributed` · 4 份来源)
- [[pattern/write-once-idempotent-tool-retry|Agent 工具调用超时与 Write-Once 幂等重试模式]] (`ai-agent` · 3 份来源)
- [[pattern/event-driven-multimodal-screen-sampling|事件驱动的多模态共享屏幕采集与防抖抽帧模式]] (`ai-agent` · 2 份来源)
- [[pattern/llm-structured-output-resilience|LLM 结构化输出容错、条目级降级与确定性 Grounding]] (`ai-agent` · 2 份来源)

## 个人架构决策记录 ADR (`decisions/`)

- [[decision/adr-foreground-background-voice-architecture|ADR：Voice Agent 采用前后台分离架构并强制写工具 Write-Once]] (`ai-agent` · 17 份来源)
- [[decision/adr-anti-bypass-high-fidelity-qa|ADR：自动化验收坚持 UI 真实闭环与 Anti-Bypass 零妥协原则]] (`testing-qa` · 8 份来源)
- [[decision/adr-openfga-rebac-over-opa|ADR：复杂协作权限采用 OpenFGA (ReBAC) 而非纯 OPA 策略引擎]] (`security-auth` · 8 份来源)
- [[decision/adr-okf-llm-wiki-over-pure-rag|ADR：长期复用知识采用编译型 OKF / LLM Wiki，而非纯向量 RAG]] (`knowledge-architecture` · 6 份来源)
- [[decision/adr-deterministic-grounding-over-post-regex|ADR：移除后置正则语义裁判，转向确定性 Grounding 与自动化 Evals]] (`ai-agent` · 4 份来源)
- [[decision/adr-event-driven-screen-capture|ADR：共享屏幕多模态理解采用事件驱动抽帧而非固定频率截屏]] (`ai-agent` · 2 份来源)

## 高复利产出（复盘 / 博客工坊 / 避坑清单）

- [[review/weekly-2026-12-27|周度工程复盘与个人感悟（2026-12-20 ~ 2026-12-27）]] (`review` · `2026-12-27`)
- [[draft/outline-01-anti-bypass-ui-overlay-e2e-engineering|写作大纲 #1：复杂工作台自动化测试为什么总漏 Bug？浮层治理与 Anti-Bypass 实战]] (`draft` · `2026-12-27`)
- [[draft/blog-topic-pool|个人博客高复利选题池（空白主题分析）]] (`draft` · `2026-12-27`)
- [[draft/outline-02-tx-es-consistency-and-projection-pitfalls|写作大纲 #2：事务内先查后改踩出的自死锁与 ES 延迟坑：写后跨视图一致性实践]] (`draft` · `2026-12-27`)
- [[draft/outline-03-llm-structured-output-grounding|写作大纲 #3：strict json_schema 不是银弹：LLM 结构化输出容错与确定性 Grounding 实践]] (`draft` · `2026-12-27`)
- [[checklist/pitfalls-all|PR 前领域反模式与避坑自查清单（全领域）]] (`checklist` · `2026-12-27`)

## Wiki 健康巡检摘要 (`lint`)

- **健康度评分**：`96/100`
- **断链检测**：0 处
- **磁盘缺失页**：0 处
- **未索引文件**：0 处
- **孤岛节点**：0 处
- **长期未更新主题（>90 天）**：4 处
- **脱敏泄露复核**：0 处（目标恒为 0）
