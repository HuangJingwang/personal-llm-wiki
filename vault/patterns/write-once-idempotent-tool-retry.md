---
okf_version: "0.2"
type: "Pattern"
pattern_kind: "engineering-pattern"
severity: "critical"
id: "pattern/write-once-idempotent-tool-retry"
slug: "write-once-idempotent-tool-retry"
title: "Agent 工具调用超时与 Write-Once 幂等重试模式"
description: "工具调用超时但不确定下游是否成功时，借助幂等键与状态回查避免 LLM 重试触发重复写入。"
domain: "ai-agent"
tags: ["engineering-pattern", "critical", "ai-agent"]
status: "active"
confidence: "high"
sources_count: 3
source_latest_at: "2026-12-27"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "aster:voice-agent-practice-04-write-once"
    title: "Voice Agent 实践与落地（四）：工具调用超时，怎样重试才不会重复写入？"
    date: "2026-11-22"
    kind: "aster_post"
  - source_id: "exp:qa-experiences:EXP-TEMP-20261203-02"
    title: "Apply/Snapshot 全配置矩阵必须覆盖正向写入、反向排除与前后端联动边界"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "git-cluster:llm-structured-output-and-grounding"
    title: "高频工程主题：LLM 结构化输出容错、自愈重试与确定性 Grounding"
    date: "2026-12-27"
    kind: "git_theme_cluster"
links: ["[[concept/voice-agent|Voice Agent 与实时语音架构]]", "[[concept/foreground-background-memory|前后台分离与 Agent 长期记忆管理]]", "[[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# Agent 工具调用超时与 Write-Once 幂等重试模式

> **卡片类型**：`工程模式 (Pattern)` ｜ **风险等级**：`critical` ｜ **领域**：`AI Agent 与多模态系统` ｜ **来源证据**：3 份

## 问题场景

LLM 触发创建任务、更新记录或发送外部通知的写工具时遭遇网络超时或网关 504，模型自动再次发起工具调用。

## 根因剖析

调用方超时不等于服务端未执行；缺少请求级幂等键和结果回读机制时，LLM 的重试会制造脏数据和重复副作用。

## 解法要点与防线

- 为所有带副作用的工具分配确定性业务幂等键（Idempotency Key / Request Token）；
- 超时恢复前优先查询业务状态或利用服务端唯一约束做 Write-Once 保护；
- 并发修改场景叠加乐观锁版本校验，向模型返回可理解的冲突提示而非静默覆盖。

## 权衡取舍

- 需要服务端与工具封装层共同维护幂等表或状态字段；
- 重试策略需区分只读查询与写操作，避免一刀切自动重试。

## PR 前自查清单

- [ ] 所有写类 Agent Tool 是否具备幂等键或唯一约束防止重试重复写入
- [ ] 超时后是否先回查状态/返回明确不确定语义，而不是盲目重放写请求

## 一线脱敏经验佐证

### Apply/Snapshot 全配置矩阵必须覆盖正向写入、反向排除与前后端联动边界

- **漏检/踩坑特征**：只跑默认全量套用，未覆盖 tree=OFF/fields=OFF/views=OFF/statuses=OFF 裁剪、绝对日期 shift、bind_existing_only、幂等键换参冲突与过期 expectedVersion 乐观锁
- **必查防线**：在 Apifox（9100914）和桌面 E2E 中同时验证 UI 开关联动（fields=OFF 降为 8/9 且隐藏字段策略、tree=OFF 禁用属性下拉并隐藏日期处理）、R1-R5 独立业务回读（关闭项绝不落库、开启项精确落库）以及 409 幂等/乐观锁边界

## 关联概念

- [[concept/voice-agent|Voice Agent 与实时语音架构]]
- [[concept/foreground-background-memory|前后台分离与 Agent 长期记忆管理]]
- [[concept/database-tx-and-consistency|数据库事务、存储引擎与跨视图一致性]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `aster:voice-agent-practice-04-write-once` | Voice Agent 实践与落地（四）：工具调用超时，怎样重试才不会重复写入？ | `aster_post` | `2026-11-22` |
| `exp:qa-experiences:EXP-TEMP-20261203-02` | Apply/Snapshot 全配置矩阵必须覆盖正向写入、反向排除与前后端联动边界 | `experience_entry` | `2026-12-03` |
| `git-cluster:llm-structured-output-and-grounding` | 高频工程主题：LLM 结构化输出容错、自愈重试与确定性 Grounding | `git_theme_cluster` | `2026-12-27` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
