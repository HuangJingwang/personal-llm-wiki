---
okf_version: "0.2"
type: "Concept"
id: "concept/rag-and-okf-wiki"
slug: "rag-and-okf-wiki"
title: "从 RAG 到 OKF 0.2 与编译型 LLM Wiki"
description: "系统比较传统 RAG、GraphRAG、LightRAG、PageIndex、时序图谱与编译型 LLM Wiki，并以 OKF 0.2 统一元数据、来源溯源与信任信号。"
domain: "knowledge-architecture"
tags: ["OKF", "LLM Wiki", "RAG", "GraphRAG", "LightRAG", "知识图谱"]
status: "active"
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
links: ["[[concept/llm-structured-output-grounding|LLM 结构化输出容错与确定性 Grounding]]", "[[concept/foreground-background-memory|前后台分离与 Agent 长期记忆管理]]", "[[concept/elasticsearch-and-search|Elasticsearch 倒排索引与检索一致性]]", "[[decision/adr-okf-llm-wiki-over-pure-rag|ADR：长期复用知识采用编译型 OKF / LLM Wiki，而非纯向量 RAG]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# 从 RAG 到 OKF 0.2 与编译型 LLM Wiki

> **领域**：`知识架构与 OKF / RAG` ｜ **状态**：`active` ｜ **信任等级**：`high` ｜ **支撑来源**：6 份 ｜ **最近活跃**：`2026-12-27`

## 核心定义与边界

系统比较传统 RAG、GraphRAG、LightRAG、PageIndex、时序图谱与编译型 LLM Wiki，并以 OKF 0.2 统一元数据、来源溯源与信任信号。

## 核心机制与知识骨架

- 传统 RAG：先把相关原文找出来
- 业务资料在模型之外，回答依据从哪里来
- RAG 怎样把外部资料接进回答
- RAG 怎样工作
- 时序知识图谱：把事实的变化也记录下来
- 负责人变了，旧关系应该覆盖还是保留
- 把事实的有效时间与记录时间分开
- 时序知识图谱怎样工作
- LLM Wiki：把整理好的知识保存下来
- 同一个问题，为什么每次都要重新整理资料

## 实践边界与关键取舍

- 语义切分： 根据相邻句子的语义变化确定边界，尽量保留完整话题，但计算成本更高。
- 结合最近对话补全项目、任务和时间意图，再用与文档索引匹配的 Embedding 模型生成问题向量，避免“这个接口”这样的指代直接进入检索。
- 幂等性约束 ：重试必须沿用原商户订单号，避免重复扣款。
- Agentic RAG 让查询根据已有结果继续调整，避免把所有来源都查一遍。
- 材料足以支持结论后，再组织回答，避免把整理时的遗漏带进答案。
- OKF 没有规定企业必须采用同一套知识分类。

## 个人认知与实践演进时间线

- `2026-05-30` **【AI会议纪要实践】mapReduce、RAG 与结构化输出** (`aster_post`) — 本人一直在做会议系统相关的内容，但我们自己的会议模块里，之前一直缺少一个比较完整的自动会议纪要能力。这个功能其实并不新。像钉钉、飞书、腾讯会议这类成熟会议产品，早在几年前就已经上线了 AI 会议
- `2026-09-17` **从 RAG 到 OKF 0.2：让会议助手用对知识（上）** (`aster_post`) — 从会议中的实时检索、上下文与时序问题出发，完整介绍 RAG、GraphRAG 和 LightRAG 的流程、案例与取舍。
- `2026-09-17` **从 RAG 到 OKF 0.2：让会议助手用对知识（中）** (`aster_post`) — 围绕同样的三个会议问题，完整展开时序知识图谱、PageIndex 和 Agentic RAG 的机制、步骤与适用边界。
- `2026-09-17` **从 RAG 到 OKF 0.2：让会议助手用对知识（下）** (`aster_post`) — 完整介绍 LLM Wiki 与 OKF 0.2，保留来源、时效和计算核验说明，并结合完整对比表讨论会议助手的组合设计。
- `2026-12-26` **个人知识复利笔记：从检索增强到编译型 LLM Wiki** (`inbox_reflection`) — 过去写过不少文章，也踩过很多一线工程坑，但这些素材一直分散在博客、项目 commit、排障经验和零散笔记里。每次遇到类似问题，都要重新翻记录或靠记忆回想。
- `2026-12-27` **Personal OKF / LLM Wiki** (`aster_project`) — 离线优先的编译型个人知识引擎：零第三方核心依赖，自动把博客、工程复盘与随笔脱敏蒸馏为双向链接 Markdown、混合图谱检索（FTS5 + PPR/RRF）与 Agent 可读上下文包。

## 双向关联网络

### 关联架构决策（ADR）

- [[decision/adr-okf-llm-wiki-over-pure-rag|ADR：长期复用知识采用编译型 OKF / LLM Wiki，而非纯向量 RAG]]

### 相邻概念节点

- [[concept/llm-structured-output-grounding|LLM 结构化输出容错与确定性 Grounding]]
- [[concept/foreground-background-memory|前后台分离与 Agent 长期记忆管理]]
- [[concept/elasticsearch-and-search|Elasticsearch 倒排索引与检索一致性]]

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
