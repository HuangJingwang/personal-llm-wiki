---
okf_version: "0.2"
type: "Decision"
id: "decision/adr-okf-llm-wiki-over-pure-rag"
slug: "adr-okf-llm-wiki-over-pure-rag"
title: "ADR：长期复用知识采用编译型 OKF / LLM Wiki，而非纯向量 RAG"
description: "将长期演进的概念、工程模式与架构决策预编译为 OKF 0.2 Markdown + SQLite FTS5，按需回查原文，避免每次提问重复拼凑切片。"
domain: "knowledge-architecture"
tags: ["ADR", "架构决策", "knowledge-architecture"]
status: "accepted"
confidence: "high"
sources_count: 6
source_latest_at: "2026-12-27"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "aster:rag-to-okf-02-part-1"
    title: "从 RAG 到 OKF 0.2：让会议助手用对知识（上）"
    date: "2026-09-17"
    kind: "aster_post"
  - source_id: "aster:rag-to-okf-02-part-2"
    title: "从 RAG 到 OKF 0.2：让会议助手用对知识（中）"
    date: "2026-09-17"
    kind: "aster_post"
  - source_id: "aster:rag-to-okf-02-part-3"
    title: "从 RAG 到 OKF 0.2：让会议助手用对知识（下）"
    date: "2026-09-17"
    kind: "aster_post"
  - source_id: "inbox:2026-12-26-okf-compounding-reflection"
    title: "个人知识复利笔记：从检索增强到编译型 LLM Wiki"
    date: "2026-12-26"
    kind: "inbox_reflection"
  - source_id: "aster:personal-llm-wiki"
    title: "Personal OKF / LLM Wiki"
    date: "2026-12-27"
    kind: "aster_project"
  - source_id: "aster:juejin-7645208859775418403"
    title: "【AI会议纪要实践】mapReduce、RAG 与结构化输出"
    date: "2026-05-30"
    kind: "aster_post"
links: ["[[concept/rag-and-okf-wiki|从 RAG 到 OKF 0.2 与编译型 LLM Wiki]]", "[[concept/elasticsearch-and-search|Elasticsearch 倒排索引与检索一致性]]", "[[pattern/zero-secret-persistence-and-observability|试调零明文凭证落盘与全副本可观测性防线]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# ADR：长期复用知识采用编译型 OKF / LLM Wiki，而非纯向量 RAG

> **决策状态**：`Accepted` ｜ **领域**：`知识架构与 OKF / RAG` ｜ **依据来源**：6 份

## 背景与约束 (Context)

随着文章、排障经验与项目演进增多，传统向量 RAG 面临跨文档多跳漏证据、切块丢失成立条件、结论过时难以修订等痛点。

## 核心决策 (Decision)

采用「原文只读 + 增量编译型 Markdown Wiki（OKF 0.2 元数据 + 双向链接 + Provenance）+ SQLite FTS5 毫秒检索」作为个人与 Agent 共享的知识内核。

## 放弃的备选方案

- 纯切块向量 RAG：每次查询临时重组，切块易割裂前提条件，缺少持续修订机制；
- 重型全量 GraphRAG 社区重建：个人场景下 LLM 建图与全量更新成本过高且社区划分未必贴合业务视角。

## 权衡取舍与代价 (Trade-offs)

- 需要承担增量更新定位、断链与陈旧节点（staleness）巡检责任；
- 实时高频变更状态（如在线任务进度）仍回查业务系统，不硬塞进静态 Wiki。

## 何时重新评估 (Revisit Conditions)

- 当语料规模突破十万级文档且纯关键词/图导航召回明显不足时，再叠加轻量混合向量召回层。

## 关联知识节点

- [[concept/rag-and-okf-wiki|从 RAG 到 OKF 0.2 与编译型 LLM Wiki]]
- [[concept/elasticsearch-and-search|Elasticsearch 倒排索引与检索一致性]]
- [[pattern/zero-secret-persistence-and-observability|试调零明文凭证落盘与全副本可观测性防线]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `aster:rag-to-okf-02-part-1` | 从 RAG 到 OKF 0.2：让会议助手用对知识（上） | `aster_post` | `2026-09-17` |
| `aster:rag-to-okf-02-part-2` | 从 RAG 到 OKF 0.2：让会议助手用对知识（中） | `aster_post` | `2026-09-17` |
| `aster:rag-to-okf-02-part-3` | 从 RAG 到 OKF 0.2：让会议助手用对知识（下） | `aster_post` | `2026-09-17` |
| `inbox:2026-12-26-okf-compounding-reflection` | 个人知识复利笔记：从检索增强到编译型 LLM Wiki | `inbox_reflection` | `2026-12-26` |
| `aster:personal-llm-wiki` | Personal OKF / LLM Wiki | `aster_project` | `2026-12-27` |
| `aster:juejin-7645208859775418403` | 【AI会议纪要实践】mapReduce、RAG 与结构化输出 | `aster_post` | `2026-05-30` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
