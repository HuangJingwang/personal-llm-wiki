---
okf_version: "0.2"
type: "Decision"
id: "decision/adr-openfga-rebac-over-opa"
slug: "adr-openfga-rebac-over-opa"
title: "ADR：复杂协作权限采用 OpenFGA (ReBAC) 而非纯 OPA 策略引擎"
description: "针对文档/项目/工作空间等强层级继承与对象共享场景，选择基于关系图谱的 OpenFGA，而非以无状态策略评估见长的 OPA。"
domain: "security-auth"
tags: ["ADR", "架构决策", "security-auth"]
status: "accepted"
confidence: "high"
sources_count: 8
source_latest_at: "2025-04-15"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "aster:juejin-7455516226238152755"
    title: "权限系统探索-ReBAC典型实践——OpenFGA与图数据库"
    date: "2025-01-03"
    kind: "aster_post"
  - source_id: "aster:juejin-7461284240140517427"
    title: "权限系统探索-ReBAC框架——OpenFGA实战"
    date: "2025-01-20"
    kind: "aster_post"
  - source_id: "aster:juejin-7454060947092946982"
    title: "权限系统探索-权限模型、策略、ReBAC"
    date: "2024-12-31"
    kind: "aster_post"
  - source_id: "aster:juejin-7471967132738764851"
    title: "权限系统探索-OpenFGA的Search With Permissions问题"
    date: "2025-02-18"
    kind: "aster_post"
  - source_id: "aster:juejin-7449230223788212251"
    title: "关于OpenFGA：必须知道的一些概念（全网唯一中文介绍）"
    date: "2024-12-19"
    kind: "aster_post"
  - source_id: "aster:juejin-7453005040572432411"
    title: "权限系统探索-为什么我不推荐用OPA实现权限系统"
    date: "2024-12-28"
    kind: "aster_post"
  - source_id: "aster:juejin-7469954995217088562"
    title: "权限系统探索-快速部署OpenFGA"
    date: "2025-02-12"
    kind: "aster_post"
  - source_id: "aster:juejin-7483158015191662626"
    title: "权限系统探索-OpenFGA的CLI和模块化模型使用"
    date: "2025-03-19"
    kind: "aster_post"
links: ["[[concept/openfga-and-rebac-auth|ReBAC 关系权限模型与 OpenFGA 实战]]", "[[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]", "[[pattern/transaction-es-consistency-and-projection|事务内禁用 ES 读后写与跨视图投影一致校验]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# ADR：复杂协作权限采用 OpenFGA (ReBAC) 而非纯 OPA 策略引擎

> **决策状态**：`Accepted` ｜ **领域**：`权限模型与安全防线` ｜ **依据来源**：8 份

## 背景与约束 (Context)

协作型产品存在组织、空间、文件夹、文档、任务等多层嵌套共享关系，既需要单点鉴权也需要列表过滤（Search With Permissions）。

## 核心决策 (Decision)

选用 OpenFGA 实现 ReBAC（基于关系的访问控制）模型，并通过模块化授权模型与受控列表过滤策略落地。

## 放弃的备选方案

- OPA（Open Policy Agent）：擅长无状态规则/属性判定（ABAC），但处理深层动态对象关系图时需将大量关系数据同步进内存，维护成本高。

## 权衡取舍与代价 (Trade-offs)

- 需要做好业务数据与关系元组（Tuple）的同步一致性；
- 超大列表的 Search With Permissions 需结合业务索引预过滤控制延迟。

## 何时重新评估 (Revisit Conditions)

- 若未来出现大量与对象关系无关的动态风控/合规规则，可在网关层与 OPA 组合而非二选一。

## 关联知识节点

- [[concept/openfga-and-rebac-auth|ReBAC 关系权限模型与 OpenFGA 实战]]
- [[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]
- [[pattern/transaction-es-consistency-and-projection|事务内禁用 ES 读后写与跨视图投影一致校验]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `aster:juejin-7455516226238152755` | 权限系统探索-ReBAC典型实践——OpenFGA与图数据库 | `aster_post` | `2025-01-03` |
| `aster:juejin-7461284240140517427` | 权限系统探索-ReBAC框架——OpenFGA实战 | `aster_post` | `2025-01-20` |
| `aster:juejin-7454060947092946982` | 权限系统探索-权限模型、策略、ReBAC | `aster_post` | `2024-12-31` |
| `aster:juejin-7471967132738764851` | 权限系统探索-OpenFGA的Search With Permissions问题 | `aster_post` | `2025-02-18` |
| `aster:juejin-7449230223788212251` | 关于OpenFGA：必须知道的一些概念（全网唯一中文介绍） | `aster_post` | `2024-12-19` |
| `aster:juejin-7453005040572432411` | 权限系统探索-为什么我不推荐用OPA实现权限系统 | `aster_post` | `2024-12-28` |
| `aster:juejin-7469954995217088562` | 权限系统探索-快速部署OpenFGA | `aster_post` | `2025-02-12` |
| `aster:juejin-7483158015191662626` | 权限系统探索-OpenFGA的CLI和模块化模型使用 | `aster_post` | `2025-03-19` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
