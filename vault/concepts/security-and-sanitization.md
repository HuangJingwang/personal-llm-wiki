---
okf_version: "0.2"
type: "Concept"
id: "concept/security-and-sanitization"
slug: "security-and-sanitization"
title: "研发安全边界与敏感信息脱敏治理"
description: "录制试调禁止落盘明文 Token/Cookie、Webhook 真实签发与轮换验证，以及个人知识库脱离企业内网的强脱敏红线。"
domain: "security-auth"
tags: ["安全", "脱敏", "Webhook", "隐私边界"]
status: "active"
confidence: "high"
sources_count: 4
source_latest_at: "2026-12-16"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "exp:qa-experiences:EXP-AUTO-001"
    title: "Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:ops-experiences:EXP-GEN-20261204-02"
    title: "录制与试调接口禁止落盘明文 Token 或 Cookie"
    date: "2026-12-04"
    kind: "experience_entry"
  - source_id: "aster:transformer-from-token-to-generation"
    title: "【AI概念学习】LLM 和 Transformer 基础知识"
    date: "2026-06-24"
    kind: "aster_post"
  - source_id: "exp:qa-experiences:EXP-GEN-007"
    title: "禁止把页面阻塞红字或接口关键配置为空默认归因于本地环境而跳过校验"
    date: "2026-12-03"
    kind: "experience_entry"
links: ["[[concept/openfga-and-rebac-auth|ReBAC 关系权限模型与 OpenFGA 实战]]", "[[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]", "[[concept/rag-and-okf-wiki|从 RAG 到 OKF 0.2 与编译型 LLM Wiki]]", "[[pattern/anti-bypass-high-fidelity-testing|Anti-Bypass 防绕过与高保真端到端验证模式]]", "[[pattern/zero-secret-persistence-and-observability|试调零明文凭证落盘与全副本可观测性防线]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# 研发安全边界与敏感信息脱敏治理

> **领域**：`权限模型与安全防线` ｜ **状态**：`active` ｜ **信任等级**：`high` ｜ **支撑来源**：4 份 ｜ **最近活跃**：`2026-12-16`

## 核心定义与边界

录制试调禁止落盘明文 Token/Cookie、Webhook 真实签发与轮换验证，以及个人知识库脱离企业内网的强脱敏红线。

## 核心机制与知识骨架

- 从用户输入，到模型生成
- 先看总览：大模型流程分三层
- 文本不是直接进模型：Tokenizer 和 Token ID
- 不同模型的 Token ID 一样吗？

## 实践边界与关键取舍

- Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递
- 当一个 batch 里不同样本长度不同，短句会补 PAD token（例如 <pad），padding mask 会防止模型关注这些无意义位置。
- 审图与写断言时，页面出现任何红色阻塞提示（如 [role=alert]、-issue）或核心能力开关/URL 字段返回 null，必须立刻追查后端读取键与环境配置源码，禁止写 if (meta.xxx) 静默跳过；确属环境缺口必须有配置实锤证据并显式标注

## 个人认知与实践演进时间线

- `2026-06-24` **【AI概念学习】LLM 和 Transformer 基础知识** (`aster_post`) — 这篇文章梳理 LLM 推理链路、Transformer 架构、解码策略、训练与应用增强，并修正 attention、mask、LM Head、temperature、KV Cache 等容易混淆的概念。
- `2026-12-03` **Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递** (`experience_entry`) — AUTO-02 强断言 /rules/query 返回合法 http(s)://.../webhooks 且 GET /rules/{id}/webhook-url 创建与轮换前后均返回准确解密 URL；AUTO-05 
- `2026-12-03` **禁止把页面阻塞红字或接口关键配置为空默认归因于本地环境而跳过校验** (`experience_entry`) — 审图与写断言时，页面出现任何红色阻塞提示（如 [role=alert]、*-issue）或核心能力开关/URL 字段返回 null，必须立刻追查后端读取键与环境配置源码，禁止写 if (meta.xxx) 静默跳过；确属
- `2026-12-04` **录制与试调接口禁止落盘明文 Token 或 Cookie** (`experience_entry`) — 共享剧本只保留脱敏占位或运行时注入 Header，个人临时剧本统一放入 flows/local/。

## 双向关联网络

### 关联工程模式与反模式

- [[pattern/anti-bypass-high-fidelity-testing|Anti-Bypass 防绕过与高保真端到端验证模式]]
- [[pattern/zero-secret-persistence-and-observability|试调零明文凭证落盘与全副本可观测性防线]]

### 相邻概念节点

- [[concept/openfga-and-rebac-auth|ReBAC 关系权限模型与 OpenFGA 实战]]
- [[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]
- [[concept/rag-and-okf-wiki|从 RAG 到 OKF 0.2 与编译型 LLM Wiki]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `exp:qa-experiences:EXP-AUTO-001` | Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递 | `experience_entry` | `2026-12-03` |
| `exp:ops-experiences:EXP-GEN-20261204-02` | 录制与试调接口禁止落盘明文 Token 或 Cookie | `experience_entry` | `2026-12-04` |
| `aster:transformer-from-token-to-generation` | 【AI概念学习】LLM 和 Transformer 基础知识 | `aster_post` | `2026-06-24` |
| `exp:qa-experiences:EXP-GEN-007` | 禁止把页面阻塞红字或接口关键配置为空默认归因于本地环境而跳过校验 | `experience_entry` | `2026-12-03` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
