---
okf_version: "0.2"
type: "Concept"
id: "concept/pulsar-and-event-streaming"
slug: "pulsar-and-event-streaming"
title: "Apache Pulsar、BookKeeper 与高性能消息队列"
description: "存算分离消息中间件架构解析，涵盖 Pulsar 定时消息、BookKeeper 存储引擎、Disruptor 内存环形队列与 EventBus 解耦模式。"
domain: "backend-distributed"
tags: ["Pulsar", "BookKeeper", "Disruptor", "消息队列"]
status: "active"
confidence: "high"
sources_count: 5
source_latest_at: "2026-12-07"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "aster:juejin-7581741663184011299"
    title: "【pulsar】pulsar的定时发送实现原理"
    date: "2025-12-10"
    kind: "aster_post"
  - source_id: "aster:juejin-7439999637479882789"
    title: "【深入理解disruptor】高性能内存队列的实现原理以及应用"
    date: "2024-11-22"
    kind: "aster_post"
  - source_id: "aster:juejin-7586208617604448290"
    title: "【BookKeeper】pulsar的存储实现原理"
    date: "2025-12-22"
    kind: "aster_post"
  - source_id: "aster:juejin-7428851813304795171"
    title: "一文搞定EventBus（含示例及源码解析）"
    date: "2024-10-24"
    kind: "aster_post"
  - source_id: "aster:websocket-gateway-overhaul"
    title: "WebSocket 实时网关全链路性能优化与多节点治理实践"
    date: "2026-12-04"
    kind: "aster_post"
links: ["[[concept/websocket-high-concurrency|WebSocket 高并发网关与消息可靠投递]]", "[[concept/jvm-concurrency-and-zgc|Modern Java (JDK 21)、虚拟线程与分代 ZGC]]", "[[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]", "[[pattern/websocket-resync-and-multinode-governance|WebSocket 多节点路由治理与 topicVersion 断线补偿模式]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# Apache Pulsar、BookKeeper 与高性能消息队列

> **领域**：`高并发后端与分布式基础` ｜ **状态**：`active` ｜ **信任等级**：`high` ｜ **支撑来源**：5 份 ｜ **最近活跃**：`2026-12-07`

## 核心定义与边界

存算分离消息中间件架构解析，涵盖 Pulsar 定时消息、BookKeeper 存储引擎、Disruptor 内存环形队列与 EventBus 解耦模式。

## 核心机制与知识骨架

- 结合源码分析
- 完整处理流程
- 什么是disruptor
- 与常见内存队列比较
- disruptor的组件
- 高性能原理
- 为什么需要BookKeeper
- BookKeeper介绍
- Entry
- Ledgers

## 实践边界与关键取舍

- 所以，如果是要填充字节解决伪共享问题，填充的字节变量必须在目标变量前后。
- int bufferSize = 1024; // 必须是2的幂
- 因此，EditLog 的存储必须具备 强一致性、高可靠性和低延迟写入 的特性。
- 因为如果我们要写入数据，必须要指定ledger，流程永远是
- 包括谷歌官方都不建议使用EventBus，下面的说明大致说的是，EventBus很多年前就设计了，并且列举了一些缺点，感兴趣的可以查看EventBus的说明文档：<https://github.com/google/guava/wiki/EventBusExplainedeventbus。
- 更深一层的问题在于：如果靠单机内存死扛这些有状态结构，即便加上定时清理，也不可避免地要处理“在线静默防误杀”“60 秒宽限期滞留”以及“断连/重连 TOCTOU 竞态”等一系列棘手难题。

## 个人认知与实践演进时间线

- `2024-10-24` **一文搞定EventBus（含示例及源码解析）** (`aster_post`) — 前言 日常开发中经常遇到一个业务发生之后需要触发好几个业务点，比如订单支付完成之后需要发送短信、送会员积分、发送优惠券等。在分布式系统中我们可以通过消息队列实现，各个系统之间订阅支付成功事件，然后实现
- `2024-11-22` **【深入理解disruptor】高性能内存队列的实现原理以及应用** (`aster_post`) — 前言 大家好哇，我又来了。 最近在工作中接触到了一个开源的内存队列框架--disruptor，所以闲下来就研究一下。发现这个东西非常适合于生产者消费者模型，所以深入研究一下其原理，此篇算是比较清晰易懂
- `2025-12-10` **【pulsar】pulsar的定时发送实现原理** (`aster_post`) — 背景 在我们的项目中，业务中常常需要解决定时提醒，定时发布等需求，而我们会常常使用pulsar的定时消息作为我们的定时处理的方案，而pulsar天然支持定时消息的发送。Pulsar 原生支持定时消息发
- `2025-12-22` **【BookKeeper】pulsar的存储实现原理** (`aster_post`) — Pulsar 核心架构特点之一就是计算和存储分离（Broker 负责消息处理，BookKeeper 负责消息存储）。想搞明白 Pulsar 的存储机制，就不得不先了解一下 BookKeeper。
- `2026-12-04` **WebSocket 实时网关全链路性能优化与多节点治理实践** (`aster_post`) — 复盘实时协同场景下 WebSocket 网关的完整演进：从单房间高频广播扇出引发的 8 大根因（D1–D8）定位与 Phase 1–4 治理，到废除每连接常驻虚拟线程（改无线程异步串行状态机 + 正文 O(1) 预序列化

## 双向关联网络

### 关联工程模式与反模式

- [[pattern/websocket-resync-and-multinode-governance|WebSocket 多节点路由治理与 topicVersion 断线补偿模式]]

### 相邻概念节点

- [[concept/websocket-high-concurrency|WebSocket 高并发网关与消息可靠投递]]
- [[concept/jvm-concurrency-and-zgc|Modern Java (JDK 21)、虚拟线程与分代 ZGC]]
- [[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `aster:juejin-7581741663184011299` | 【pulsar】pulsar的定时发送实现原理 | `aster_post` | `2025-12-10` |
| `aster:juejin-7439999637479882789` | 【深入理解disruptor】高性能内存队列的实现原理以及应用 | `aster_post` | `2024-11-22` |
| `aster:juejin-7586208617604448290` | 【BookKeeper】pulsar的存储实现原理 | `aster_post` | `2025-12-22` |
| `aster:juejin-7428851813304795171` | 一文搞定EventBus（含示例及源码解析） | `aster_post` | `2024-10-24` |
| `aster:websocket-gateway-overhaul` | WebSocket 实时网关全链路性能优化与多节点治理实践 | `aster_post` | `2026-12-04` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
