---
okf_version: "0.2"
type: "Concept"
id: "concept/jvm-concurrency-and-zgc"
slug: "jvm-concurrency-and-zgc"
title: "Modern Java (JDK 21)、虚拟线程与分代 ZGC"
description: "从 JDK 8 升级到 JDK 21 的语言特性、虚拟线程调度模型、ZGC/分代 ZGC 低延迟垃圾回收，以及 Redisson 分布式锁并发控制。"
domain: "backend-distributed"
tags: ["Java", "JDK21", "虚拟线程", "ZGC", "并发"]
status: "active"
confidence: "high"
sources_count: 8
source_latest_at: "2026-12-07"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "aster:juejin-7445774807880450099"
    title: "一文搞定虚拟线程！java21最重要的新特性"
    date: "2024-12-08"
    kind: "aster_post"
  - source_id: "aster:juejin-7537291323561246754"
    title: "【JDK新特性】聊聊ZGC的核心原理"
    date: "2025-08-12"
    kind: "aster_post"
  - source_id: "aster:juejin-7567612404570308660"
    title: "【JDK新特性】分代ZGC到底做了哪些优化？"
    date: "2025-11-02"
    kind: "aster_post"
  - source_id: "aster:easy-yapi-micronaut"
    title: "easy-yapi-micronaut"
    date: "2026-06-16"
    kind: "aster_project"
  - source_id: "aster:juejin-7432552059289829376"
    title: "JDK8 升到21，语言新工具快速上手！"
    date: "2024-11-02"
    kind: "aster_post"
  - source_id: "aster:juejin-7427044452018454563"
    title: "多线程对分布式值进行自增+Redission的分布式锁源码解读"
    date: "2024-10-21"
    kind: "aster_post"
  - source_id: "aster:juejin-7430692637516546083"
    title: "JDK8 升到 21，语言新特性快速上手！"
    date: "2024-10-28"
    kind: "aster_post"
  - source_id: "aster:websocket-gateway-overhaul"
    title: "WebSocket 实时网关全链路性能优化与多节点治理实践"
    date: "2026-12-04"
    kind: "aster_post"
links: ["[[concept/websocket-high-concurrency|WebSocket 高并发网关与消息可靠投递]]", "[[concept/pulsar-and-event-streaming|Apache Pulsar、BookKeeper 与高性能消息队列]]", "[[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# Modern Java (JDK 21)、虚拟线程与分代 ZGC

> **领域**：`高并发后端与分布式基础` ｜ **状态**：`active` ｜ **信任等级**：`high` ｜ **支撑来源**：8 份 ｜ **最近活跃**：`2026-12-07`

## 核心定义与边界

从 JDK 8 升级到 JDK 21 的语言特性、虚拟线程调度模型、ZGC/分代 ZGC 低延迟垃圾回收，以及 Redisson 分布式锁并发控制。

## 核心机制与知识骨架

- 为什么需要虚拟线程
- 什么是虚拟线程
- 不适用场景
- 虚拟线程和Go语言中的协程对比
- ZGC简介
- 传统GC的痛点
- ZGC的核心优势
- GC流程
- 分代ZGC
- 分代ZGC不再使用多重映射

## 实践边界与关键取舍

- 每当创建一个平台线程时，操作系统都必须在堆栈中分配大量内存来存储线程的上下文、原生调用堆栈和 Java 调用堆栈。
- 当 G 执行阻塞操作时，G-M-P 为了防止阻塞 M，影响 LRQ 中其他 G 的执行，会调度空闲 M 来执行阻塞 M LRQ 中的其他 G
- ZGC 相比 G1 的核心优化之一就是实现了完全并发的对象转移（Concurrent Relocation） ，从而彻底消除了 G1 在转移阶段必须 STW（Stop-The-World）的瓶颈。
- 在保持染色指针机制的前提下扩展了地址空间
- 快速路径检查在应用程序使用引用对象之前是否必须执行额外的 GC 工作。
- 为了找到所有从旧代到年轻代的对象指针，垃圾回收器必须定位并访问卡表中脏字节所对应的地址范围内的所有对象字段。

## 个人认知与实践演进时间线

- `2024-10-21` **多线程对分布式值进行自增+Redission的分布式锁源码解读** (`aster_post`) — 背景 最近入职了一家新公司，有一道题需要使用redis-lock解决分布式并发问题，所以这篇文章主要研究一下redis-lock是如何实现的。 首先，题目以及解析如下： 源码解读 tryLock源码
- `2024-10-28` **JDK8 升到 21，语言新特性快速上手！** (`aster_post`) — 前言 相信不少 javaer 都知道这一句话：“版本任你发，我用 java8”。确实，对于一般的项目来说 java8 已经够用，而且稳定性以及框架组件的支持都已经很好了。但是对于当前不断革新的技术来说
- `2024-11-02` **JDK8 升到21，语言新工具快速上手！** (`aster_post`) — 前言 相信不少 javaer 都知道这一句话：“版本任你发，我用 java8”。确实，对于一般的项目来说 java8 已经够用，而且稳定性以及框架组件的支持都已经很好了。但是对于当前不断革新的技术来说
- `2024-12-08` **一文搞定虚拟线程！java21最重要的新特性** (`aster_post`) — 对于Java21的版本更新，我认为最重要的就是虚拟线程的正式使用（19为预览）。刚看到这个特性时，就感觉和go中的协程很像，应该是差不多的实现方式，也是java在逐渐进化之路上常见的的海纳百川了
- `2025-08-12` **【JDK新特性】聊聊ZGC的核心原理** (`aster_post`) — 由于公司项目采用JDK 21作为运行环境，我们直接使用了ZGC垃圾收集器。此前我对ZGC的了解仅限于其缩短STW（Stop-The-World）的特性，现在借此机会对其实现原理和核心机制进行系统
- `2025-11-02` **【JDK新特性】分代ZGC到底做了哪些优化？** (`aster_post`) — 之前介绍了ZGC，埋了个坑，说是会写分代ZGC，但是因为所在的业务组比较忙，且分代ZGC的相关资料较少，所以就搁置了一段时间，现在有时间了，就继续完成。因为网上的ZGC的资料很少介绍到分代ZGC
- `2026-06-16` **easy-yapi-micronaut** (`aster_project`) — 扩展 easy-yapi 的 Micronaut 适配能力，补充注解识别与 JDK21 支持，让接口文档生成更贴近现代 JVM 项目。
- `2026-12-04` **WebSocket 实时网关全链路性能优化与多节点治理实践** (`aster_post`) — 复盘实时协同场景下 WebSocket 网关的完整演进：从单房间高频广播扇出引发的 8 大根因（D1–D8）定位与 Phase 1–4 治理，到废除每连接常驻虚拟线程（改无线程异步串行状态机 + 正文 O(1) 预序列化

## 双向关联网络

### 相邻概念节点

- [[concept/websocket-high-concurrency|WebSocket 高并发网关与消息可靠投递]]
- [[concept/pulsar-and-event-streaming|Apache Pulsar、BookKeeper 与高性能消息队列]]
- [[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `aster:juejin-7445774807880450099` | 一文搞定虚拟线程！java21最重要的新特性 | `aster_post` | `2024-12-08` |
| `aster:juejin-7537291323561246754` | 【JDK新特性】聊聊ZGC的核心原理 | `aster_post` | `2025-08-12` |
| `aster:juejin-7567612404570308660` | 【JDK新特性】分代ZGC到底做了哪些优化？ | `aster_post` | `2025-11-02` |
| `aster:easy-yapi-micronaut` | easy-yapi-micronaut | `aster_project` | `2026-06-16` |
| `aster:juejin-7432552059289829376` | JDK8 升到21，语言新工具快速上手！ | `aster_post` | `2024-11-02` |
| `aster:juejin-7427044452018454563` | 多线程对分布式值进行自增+Redission的分布式锁源码解读 | `aster_post` | `2024-10-21` |
| `aster:juejin-7430692637516546083` | JDK8 升到 21，语言新特性快速上手！ | `aster_post` | `2024-10-28` |
| `aster:websocket-gateway-overhaul` | WebSocket 实时网关全链路性能优化与多节点治理实践 | `aster_post` | `2026-12-04` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
