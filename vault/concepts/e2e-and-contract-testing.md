---
okf_version: "0.2"
type: "Concept"
id: "concept/e2e-and-contract-testing"
slug: "e2e-and-contract-testing"
title: "桌面/Web E2E、契约测试与 k6 性能门禁"
description: "拒绝虚假通过的高保真测试工程：Anti-Bypass 防绕过原则、UI 端到端闭环、k6 性能契约套件、测试数据保留契约与 Agentic 自愈沉淀。"
domain: "testing-qa"
tags: ["E2E", "k6", "契约测试", "Anti-Bypass", "自愈"]
status: "active"
confidence: "high"
sources_count: 13
source_latest_at: "2026-12-27"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "exp:qa-experiences:EXP-AUTO-001"
    title: "Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-20261204-01"
    title: "所有新增桌面 Runner 必须强制接入 --keep-test-data 保留测试数据契约"
    date: "2026-12-04"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-TPL-004"
    title: "套用与快照的 includedProperties 必须做反向排除断言且覆盖状态迁移真实任务"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:ops-experiences:EXP-GEN-20261213-01"
    title: "[自愈沉淀] [CONTRACT-CHECK] Angular 定向 Jest 契约单测 (12 套件)"
    date: "2026-12-13"
    kind: "experience_entry"
  - source_id: "exp:ops-experiences:EXP-MEET-20261213-01"
    title: "[自愈沉淀] [CONTRACT-CHECK] Angular 定向 Jest 契约单测 (4 套件)"
    date: "2026-12-13"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-007"
    title: "禁止把页面阻塞红字或接口关键配置为空默认归因于本地环境而跳过校验"
    date: "2026-12-03"
    kind: "experience_entry"
links: ["[[concept/ui-overlay-and-layout|前端浮层生命周期、作用域隔离与防遮挡治理]]", "[[concept/llm-evaluation-and-replayer|LLM & Voice Agent 自动化评测体系]]", "[[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]", "[[pattern/transaction-es-consistency-and-projection|事务内禁用 ES 读后写与跨视图投影一致校验]]", "[[pattern/ui-overlay-isolation-and-anti-occlusion|浮层作用域隔离、防遮挡与孤儿菜单治理模式]]", "[[pattern/anti-bypass-high-fidelity-testing|Anti-Bypass 防绕过与高保真端到端验证模式]]", "[[pattern/zero-secret-persistence-and-observability|试调零明文凭证落盘与全副本可观测性防线]]", "[[decision/adr-anti-bypass-high-fidelity-qa|ADR：自动化验收坚持 UI 真实闭环与 Anti-Bypass 零妥协原则]]"]
---

# 桌面/Web E2E、契约测试与 k6 性能门禁

> **领域**：`自动化测试、Evals 与质量门禁` ｜ **信任等级**：`high` ｜ **支撑来源**：13 份 ｜ **最近活跃**：`2026-12-27`

## 核心定义与边界

拒绝虚假通过的高保真测试工程：Anti-Bypass 防绕过原则、UI 端到端闭环、k6 性能契约套件、测试数据保留契约与 Agentic 自愈沉淀。

## 实践边界与关键取舍

- Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递
- 所有新增桌面 Runner 必须强制接入 --keep-test-data 保留测试数据契约
- 新增任何 runner/.mjs 必须复用 runner/lib/keep-test-data.mjs（KEEP_TEST_DATA_ARG_OPTION、isKeepTestDataEnabled、runCleanupOrPreserve）：parseArgs 接受 --ke
- 套用与快照的 includedProperties 必须做反向排除断言且覆盖状态迁移真实任务
- 审图与写断言时，页面出现任何红色阻塞提示（如 [role=alert]、-issue）或核心能力开关/URL 字段返回 null，必须立刻追查后端读取键与环境配置源码，禁止写 if (meta.xxx) 静默跳过；确属环境缺口必须有配置实锤证据并显式标注

## 个人认知与实践演进时间线

- `2026-12-03` **任务快照必须核验子任务完整保留且富文本描述无转义污染** (`experience_entry`) — 对含子任务和富文本描述的任务执行 <INTERNAL_API_ROUTE> 后，调用 /detail 精确校验 content.nodes[0].children 包含全部子任务，且 props.description 
- `2026-12-03` **套用与快照的 includedProperties 必须做反向排除断言且覆盖状态迁移真实任务** (`experience_entry`) — 显式传 includedProperties: ["priority"] 分别测试 snapshot 与 apply，断言未勾选的子任务/描述/标签/自定义字段均未写入；在有真实任务处于被删状态的工作项上测试 statu
- `2026-12-04` **Pre 环境多副本指标需确认覆盖全部 3 个副本** (`experience_entry`) — 排查告警时先核对副本发现率 (replicasDiscovered/3)，必要时执行 ops_cli.py inspect 聚合确认。
- `2026-12-04` **所有新增桌面 Runner 必须强制接入 --keep-test-data 保留测试数据契约** (`experience_entry`) — 新增任何 runner/*.mjs 必须复用 runner/lib/keep-test-data.mjs（KEEP_TEST_DATA_ARG_OPTION、isKeepTestDataEnabled、runCleanu
- `2026-12-13` **[自愈沉淀] [CONTRACT-CHECK] Angular 定向 Jest 契约单测 (12 套件)** (`experience_entry`) — 回归验证命令: ./node_modules/.bin/jest --runInBand --no-coverage packages<INTERNAL_MODULE_PATH> packages<INTERNAL_MO
- `2026-12-13` **[自愈沉淀] [CONTRACT-CHECK] Angular 定向 Jest 契约单测 (4 套件)** (`experience_entry`) — 回归验证命令: ./node_modules/.bin/jest --runInBand --no-coverage packages<INTERNAL_MODULE_PATH>
- `2026-12-16` **[自愈沉淀] [CONTRACT-CHECK] Angular 会议模块结构校验 (check-meeting-structure) (** (`experience_entry`) — 回归验证命令: node scripts/check-package-boundaries.mjs
- `2026-12-22` **高频工程主题：性能压测（k6）与接口契约自动化验证** (`git_theme_cluster`) — 近 30 天高频工程主题「性能压测（k6）与接口契约自动化验证」，累计 3 次有效提交（近 7 天 3 次）。

## 双向关联网络

### 关联工程模式与反模式
- [[pattern/transaction-es-consistency-and-projection|事务内禁用 ES 读后写与跨视图投影一致校验]]
- [[pattern/ui-overlay-isolation-and-anti-occlusion|浮层作用域隔离、防遮挡与孤儿菜单治理模式]]
- [[pattern/anti-bypass-high-fidelity-testing|Anti-Bypass 防绕过与高保真端到端验证模式]]
- [[pattern/zero-secret-persistence-and-observability|试调零明文凭证落盘与全副本可观测性防线]]

### 关联架构决策（ADR）
- [[decision/adr-anti-bypass-high-fidelity-qa|ADR：自动化验收坚持 UI 真实闭环与 Anti-Bypass 零妥协原则]]

### 相邻概念节点
- [[concept/ui-overlay-and-layout|前端浮层生命周期、作用域隔离与防遮挡治理]]
- [[concept/llm-evaluation-and-replayer|LLM & Voice Agent 自动化评测体系]]
- [[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `exp:qa-experiences:EXP-AUTO-001` | Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-20261204-01` | 所有新增桌面 Runner 必须强制接入 --keep-test-data 保留测试数据契约 | `experience_entry` | `2026-12-04` |
| `exp:qa-experiences:EXP-TPL-004` | 套用与快照的 includedProperties 必须做反向排除断言且覆盖状态迁移真实任务 | `experience_entry` | `2026-12-03` |
| `exp:ops-experiences:EXP-GEN-20261213-01` | [自愈沉淀] [CONTRACT-CHECK] Angular 定向 Jest 契约单测 (12 套件) | `experience_entry` | `2026-12-13` |
| `exp:ops-experiences:EXP-MEET-20261213-01` | [自愈沉淀] [CONTRACT-CHECK] Angular 定向 Jest 契约单测 (4 套件) | `experience_entry` | `2026-12-13` |
| `exp:qa-experiences:EXP-GEN-007` | 禁止把页面阻塞红字或接口关键配置为空默认归因于本地环境而跳过校验 | `experience_entry` | `2026-12-03` |
| `git-cluster:performance-and-contract-testing` | 高频工程主题：性能压测（k6）与接口契约自动化验证 | `git_theme_cluster` | `2026-12-22` |
| `exp:ops-experiences:EXP-GEN-20261216-01` | [自愈沉淀] [CONTRACT-CHECK] Angular 会议模块结构校验 (check-meeting-structure) ( | `experience_entry` | `2026-12-16` |
| `exp:ops-experiences:EXP-GEN-20261204-01` | Pre 环境多副本指标需确认覆盖全部 3 个副本 | `experience_entry` | `2026-12-04` |
| `exp:qa-experiences:EXP-GEN-008` | 核心写流程必须在 UI 端走完保存与二次弹窗闭环，禁止用 API 直调替代 UI 保存 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-AUTO-002` | 自动化编辑器测试须处理 fieldset:disabled、CDK 浮层不滚动与任务抽屉更多菜单选择器 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-006` | 新建数据后 ES 关键词检索未命中时禁止默默换接口绕过 | `experience_entry` | `2026-12-03` |
