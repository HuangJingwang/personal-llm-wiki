---
okf_version: "0.2"
type: "Concept"
id: "concept/openfga-and-rebac-auth"
slug: "openfga-and-rebac-auth"
title: "ReBAC 关系权限模型与 OpenFGA 实战"
description: "细粒度关系型权限系统设计：ReBAC 与 OPA 选型对比、OpenFGA 模块化建模、图遍历、Search With Permissions 性能权衡与部署实践。"
domain: "security-auth"
tags: ["OpenFGA", "ReBAC", "权限系统", "安全"]
status: "active"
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
  - source_id: "aster:juejin-7471967132738764851"
    title: "权限系统探索-OpenFGA的Search With Permissions问题"
    date: "2025-02-18"
    kind: "aster_post"
  - source_id: "aster:juejin-7454060947092946982"
    title: "权限系统探索-权限模型、策略、ReBAC"
    date: "2024-12-31"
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
links: ["[[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]", "[[concept/security-and-sanitization|研发安全边界与敏感信息脱敏治理]]", "[[decision/adr-openfga-rebac-over-opa|ADR：复杂协作权限采用 OpenFGA (ReBAC) 而非纯 OPA 策略引擎]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# ReBAC 关系权限模型与 OpenFGA 实战

> **领域**：`权限模型与安全防线` ｜ **状态**：`active` ｜ **信任等级**：`high` ｜ **支撑来源**：8 份 ｜ **最近活跃**：`2025-04-15`

## 核心定义与边界

细粒度关系型权限系统设计：ReBAC 与 OPA 选型对比、OpenFGA 模块化建模、图遍历、Search With Permissions 性能权衡与部署实践。

## 核心机制与知识骨架

- ReBAC
- 什么是ReBAC
- OpenFGA
- 什么是OpenFGA
- 推导模型
- 文件夹模型
- 文档模型
- 问题描述
- 为什么会遇到这个问题呢？
- 方案一： Build a list of IDs, then search

## 实践边界与关键取舍

- Zanzibar指出，谷歌的大量应用基于Zanzibar鉴权，包括但不局限于Calendar, Cloud, Drive, Maps, Photos, YouTube，acl规模在万亿级别，每秒百万级请求量，三年可用性高达99.999%。
- 它不需要重复执行所有的推理过程，而是依赖缓存来避免不必要的计算。
- 同样的，如果你对于ReBAC或者OpenFGA不太熟悉的话，建议阅读前文，避免一会儿一头雾水。
- 关于OpenFGA：必须知道的一些概念（全网唯一中文介绍）
- 在使用OpenFGA做权限系统时，我们有一个必须要面对的问题——Search With Permissions。
- 所以展开就是将这样的三元组拓展为其含义的所有三元组，避免需要OpenFGA的推理过程。

## 个人认知与实践演进时间线

- `2024-12-19` **关于OpenFGA：必须知道的一些概念（全网唯一中文介绍）** (`aster_post`) — 最近在做一个权限系统，接触到了ReBAC的一些框架，如OpenFGA。但是这个项目的中文文档几近于无，翻来翻去就是那么几篇中文的介绍。看着英文的官网，满脑子雾水，虽然也能看懂，但是看的太费劲了（
- `2024-12-28` **权限系统探索-为什么我不推荐用OPA实现权限系统** (`aster_post`) — 最近老板让我实现一个可以统一全部业务的权限系统，说实话，一开始我自信满满。但是不断深入研究后，心里就开始犯嘀咕了“不是哥们，这么难的东西，你让我一个新入职没多久的人做”。但是毕竟东西都是人做的，
- `2024-12-31` **权限系统探索-权限模型、策略、ReBAC** (`aster_post`) — 最近老板让我实现一个可以统一全部业务的权限系统，说实话，一开始我自信满满。但是不断深入研究后，心里就开始慌了，尤其是带入一个业务系统的实际需求，以及构建一个可拓展的一致且准确的授权系统时，就会发
- `2025-01-03` **权限系统探索-ReBAC典型实践——OpenFGA与图数据库** (`aster_post`) — 最近在研究权限系统，选择了ReBAC作为我们统一业务的权限模型。那么本文着重于研究ReBAC的核心原理，OpenFGA的具体实践，以及为什么没有使用图数据库作为存储。
- `2025-01-20` **权限系统探索-ReBAC框架——OpenFGA实战** (`aster_post`) — 最近在研究权限系统时，发现一个非常新的概念——ReBAC，同时也深入研究了一下其开源实现框架——OpenFGA。 本文将直接带领大家手把手的使用OpenFGA去实现一个鉴权功能。 本文将直接以飞
- `2025-02-12` **权限系统探索-快速部署OpenFGA** (`aster_post`) — 配置Openfga 部署Openfga之前，我们要先去配置数据库，不然的话会默认使用内存作为数据库。 OpenFGA支持多种数据库，如PostgreSQL 14, MySQL 8 和 SQLite。
- `2025-02-18` **权限系统探索-OpenFGA的Search With Permissions问题** (`aster_post`) — 在使用OpenFGA做权限系统时，我们发现一个必须要面对的问题——Search With Permissions。 这个问题放到了OpenFGA官方文档的最后一章，也是相当的有复杂度。 问题描述
- `2025-03-19` **权限系统探索-OpenFGA的CLI和模块化模型使用** (`aster_post`) — 之前所负责的业务要上线，所以最近都没有研究OpenFGA。今天研究了一下OpenFGA的CLI以及模块化模型，所以总结出这篇文章介绍一下用法，并且给出一些常见错误的解决方案。 下载安装CLI 官

## 双向关联网络

### 关联架构决策（ADR）

- [[decision/adr-openfga-rebac-over-opa|ADR：复杂协作权限采用 OpenFGA (ReBAC) 而非纯 OPA 策略引擎]]

### 相邻概念节点

- [[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]
- [[concept/security-and-sanitization|研发安全边界与敏感信息脱敏治理]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `aster:juejin-7455516226238152755` | 权限系统探索-ReBAC典型实践——OpenFGA与图数据库 | `aster_post` | `2025-01-03` |
| `aster:juejin-7461284240140517427` | 权限系统探索-ReBAC框架——OpenFGA实战 | `aster_post` | `2025-01-20` |
| `aster:juejin-7471967132738764851` | 权限系统探索-OpenFGA的Search With Permissions问题 | `aster_post` | `2025-02-18` |
| `aster:juejin-7454060947092946982` | 权限系统探索-权限模型、策略、ReBAC | `aster_post` | `2024-12-31` |
| `aster:juejin-7449230223788212251` | 关于OpenFGA：必须知道的一些概念（全网唯一中文介绍） | `aster_post` | `2024-12-19` |
| `aster:juejin-7453005040572432411` | 权限系统探索-为什么我不推荐用OPA实现权限系统 | `aster_post` | `2024-12-28` |
| `aster:juejin-7469954995217088562` | 权限系统探索-快速部署OpenFGA | `aster_post` | `2025-02-12` |
| `aster:juejin-7483158015191662626` | 权限系统探索-OpenFGA的CLI和模块化模型使用 | `aster_post` | `2025-03-19` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
