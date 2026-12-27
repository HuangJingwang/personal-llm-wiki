---
okf_version: "0.2"
type: "Pattern"
pattern_kind: "anti-pattern"
severity: "critical"
id: "pattern/transaction-es-consistency-and-projection"
slug: "transaction-es-consistency-and-projection"
title: "事务内禁用 ES 读后写与跨视图投影一致校验"
description: "同一事务内先查后改必须绑定同一数据库事务上下文并禁用 ES 近实时查询，且写操作后须核对列表/计数投影一致性。"
domain: "backend-distributed"
tags: ["anti-pattern", "critical", "backend-distributed"]
status: "active"
confidence: "high"
sources_count: 4
source_latest_at: "2026-12-04"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "exp:qa-experiences:EXP-TEMP-20261203-03"
    title: "事务内先查后改同表必须统一绑定 .dsl(getDsl()) 与 .useEs(false)，防止 ES 延迟漏查与自死锁"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-005"
    title: "写操作落库后必须跨视图核对列表投影与侧栏聚合计数"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "aster:juejin-7435149625390989352"
    title: "【MongoDb事务原理】我对比了 Mysql 的实现，你总该明白了吧！"
    date: "2024-11-09"
    kind: "aster_post"
  - source_id: "exp:qa-experiences:EXP-TPL-001"
    title: "套用模板创建工作项后必须核验无重复默认视图标签"
    date: "2026-12-03"
    kind: "experience_entry"
links: ["[[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]", "[[concept/elasticsearch-and-search|Elasticsearch 倒排索引与检索一致性]]", "[[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# 事务内禁用 ES 读后写与跨视图投影一致校验

> **卡片类型**：`反模式防线 (Anti-Pattern)` ｜ **风险等级**：`critical` ｜ **领域**：`高并发后端与分布式基础` ｜ **来源证据**：4 份

## 问题场景

后端在事务内先按条件查询已有记录再决定插入/更新默认视图或任务，或写库后前端立即读取列表视图与侧栏聚合统计。

## 根因剖析

事务内走 ES 查询会因索引刷新延迟漏查刚写入的数据，进而重复创建或触发唯一键冲突；另开数据库连接查询则会与当前未提交事务产生锁等待甚至自死锁。

## 解法要点与防线

- 事务内先查后改同一张表时，强制复用当前事务 DSL/Connection，并显式关闭 ES 查询（直连主库当前事务）；
- 写操作完成后不仅断言接口返回 200，还要跨列表投影、详情视图与侧栏聚合计数交叉核验；
- 开关类参数（如 includedProperties）必须同时验证正向写入与反向排除，防止默认全拷贝污染。

## 权衡取舍

- 事务内直连主库会增加主库短时读压，应控制事务粒度并保持索引精准；
- 多视图跨读校验会增加集成测试耗时，但能提前拦截高危数据静默漂移。

## PR 前自查清单

- [ ] 事务内先查后改同表是否复用同一事务连接并禁用 ES 近实时查询
- [ ] 写接口变更后是否验证列表投影、详情回读与侧栏聚合计数三处一致
- [ ] 可选属性/开关矩阵是否包含反向排除（Negative Exclusion）断言

## 一线脱敏经验佐证

### 事务内先查后改同表必须统一绑定 .dsl(getDsl()) 与 .useEs(false)，防止 ES 延迟漏查与自死锁

- **漏检/踩坑特征**：同一 Command 事务内先用 CreateWorkItemCmd 插入默认视图，随后 ViewManageRepositoryImpl.findByWorkItemId 走 ES 漏查导致视图重复；补完 useEs(false) 后 save() 未绑定 getDsl() 开了第二条 DB 连接与外层行锁自死锁
- **必查防线**：同一数据库事务内执行的 Repository 读写方法（findByWorkItemId/findByNode/save/update/create/batchSave）必须全部显式绑定 .dsl(getDsl()) 且写后即读强制 .useEs(false)

### 写操作落库后必须跨视图核对列表投影与侧栏聚合计数

- **漏检/踩坑特征**：仅断言写接口返回 200 或弹窗关闭，未对照检查列表投影字段（如 progress）与侧栏目录树任务数（allTrees metricValue）
- **必查防线**：批量创建/套用数据后，同时回读详情接口、列表投影接口（如 <INTERNAL_API_ROUTE>）及目录树接口（<INTERNAL_API_ROUTE>），确认进度、状态与 metricValue 计数非 0 且一致

### 套用模板创建工作项后必须核验无重复默认视图标签

- **漏检/踩坑特征**：仅断言套用弹窗关闭或工作项节点已创建，未查 <INTERNAL_API_ROUTE> 核对视图数量与去重
- **必查防线**：套用空间/项目/工作项模板后调用 <INTERNAL_API_ROUTE>，断言不出现两套重复的「列表 / 看板 / 甘特图」，且模板自定义视图的 pin 与 config.groupBy 完整落库

## 关联概念

- [[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]
- [[concept/elasticsearch-and-search|Elasticsearch 倒排索引与检索一致性]]
- [[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `exp:qa-experiences:EXP-TEMP-20261203-03` | 事务内先查后改同表必须统一绑定 .dsl(getDsl()) 与 .useEs(false)，防止 ES 延迟漏查与自死锁 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-005` | 写操作落库后必须跨视图核对列表投影与侧栏聚合计数 | `experience_entry` | `2026-12-03` |
| `aster:juejin-7435149625390989352` | 【MongoDb事务原理】我对比了 Mysql 的实现，你总该明白了吧！ | `aster_post` | `2024-11-09` |
| `exp:qa-experiences:EXP-TPL-001` | 套用模板创建工作项后必须核验无重复默认视图标签 | `experience_entry` | `2026-12-03` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
