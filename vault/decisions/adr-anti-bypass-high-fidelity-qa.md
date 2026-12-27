---
okf_version: "0.2"
type: "Decision"
id: "decision/adr-anti-bypass-high-fidelity-qa"
slug: "adr-anti-bypass-high-fidelity-qa"
title: "ADR：自动化验收坚持 UI 真实闭环与 Anti-Bypass 零妥协原则"
description: "所有关键写操作和浮层交互必须在真实 UI + 真实后端投影链路验收，宁可暴露不稳定也不允许绕过式“修绿”。"
domain: "testing-qa"
tags: ["ADR", "架构决策", "testing-qa"]
status: "accepted"
confidence: "high"
sources_count: 8
source_latest_at: "2026-12-27"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "exp:qa-experiences:EXP-GEN-009"
    title: "设置弹窗等高层容器内弹出二级 ui-modal 时必须做 elementFromPoint 防遮挡断言"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-20261204-01"
    title: "所有新增桌面 Runner 必须强制接入 --keep-test-data 保留测试数据契约"
    date: "2026-12-04"
    kind: "experience_entry"
  - source_id: "git-cluster:performance-and-contract-testing"
    title: "高频工程主题：性能压测（k6）与接口契约自动化验证"
    date: "2026-12-22"
    kind: "git_theme_cluster"
  - source_id: "exp:qa-experiences:EXP-GEN-005"
    title: "写操作落库后必须跨视图核对列表投影与侧栏聚合计数"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-006"
    title: "新建数据后 ES 关键词检索未命中时禁止默默换接口绕过"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-007"
    title: "禁止把页面阻塞红字或接口关键配置为空默认归因于本地环境而跳过校验"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-008"
    title: "核心写流程必须在 UI 端走完保存与二次弹窗闭环，禁止用 API 直调替代 UI 保存"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-TPL-002"
    title: "任务快照必须核验子任务完整保留且富文本描述无转义污染"
    date: "2026-12-03"
    kind: "experience_entry"
links: ["[[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]", "[[concept/ui-overlay-and-layout|前端浮层生命周期、作用域隔离与防遮挡治理]]", "[[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]", "[[pattern/anti-bypass-high-fidelity-testing|Anti-Bypass 防绕过与高保真端到端验证模式]]", "[[pattern/ui-overlay-isolation-and-anti-occlusion|浮层作用域隔离、防遮挡与孤儿菜单治理模式]]", "[[pattern/transaction-es-consistency-and-projection|事务内禁用 ES 读后写与跨视图投影一致校验]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# ADR：自动化验收坚持 UI 真实闭环与 Anti-Bypass 零妥协原则

> **决策状态**：`Accepted` ｜ **领域**：`自动化测试、Evals 与质量门禁` ｜ **依据来源**：8 份

## 背景与约束 (Context)

复杂桌面端与多视图后端系统中，偷懒跳过错误横幅或用 API 直调代替 UI 保存曾导致多个线上级缺陷漏测。

## 核心决策 (Decision)

确立 Anti-Bypass 工程纪律：UI 保存必须走完二次弹窗闭环，浮层必查 elementFromPoint，写后必查列表/侧栏投影与反向排除，所有新增 Runner 强制遵守数据契约并沉淀自愈经验。

## 放弃的备选方案

- 纯后端单测 + 宽松 UI 冒烟：无法发现 z-index 遮挡、孤儿浮层、ES 同步漏查和前后端参数错位。

## 权衡取舍与代价 (Trade-offs)

- 执行耗时与环境维护成本高于纯单元测试，需要分层运行（PR 轻量契约 + 完整 E2E/k6）。

## 何时重新评估 (Revisit Conditions)

- 在保持核心主链路高保真的前提下，持续通过契约单测与 k6 压测把可下沉校验左移。

## 关联知识节点

- [[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]
- [[concept/ui-overlay-and-layout|前端浮层生命周期、作用域隔离与防遮挡治理]]
- [[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]
- [[pattern/anti-bypass-high-fidelity-testing|Anti-Bypass 防绕过与高保真端到端验证模式]]
- [[pattern/ui-overlay-isolation-and-anti-occlusion|浮层作用域隔离、防遮挡与孤儿菜单治理模式]]
- [[pattern/transaction-es-consistency-and-projection|事务内禁用 ES 读后写与跨视图投影一致校验]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `exp:qa-experiences:EXP-GEN-009` | 设置弹窗等高层容器内弹出二级 ui-modal 时必须做 elementFromPoint 防遮挡断言 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-20261204-01` | 所有新增桌面 Runner 必须强制接入 --keep-test-data 保留测试数据契约 | `experience_entry` | `2026-12-04` |
| `git-cluster:performance-and-contract-testing` | 高频工程主题：性能压测（k6）与接口契约自动化验证 | `git_theme_cluster` | `2026-12-22` |
| `exp:qa-experiences:EXP-GEN-005` | 写操作落库后必须跨视图核对列表投影与侧栏聚合计数 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-006` | 新建数据后 ES 关键词检索未命中时禁止默默换接口绕过 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-007` | 禁止把页面阻塞红字或接口关键配置为空默认归因于本地环境而跳过校验 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-008` | 核心写流程必须在 UI 端走完保存与二次弹窗闭环，禁止用 API 直调替代 UI 保存 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-TPL-002` | 任务快照必须核验子任务完整保留且富文本描述无转义污染 | `experience_entry` | `2026-12-03` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
