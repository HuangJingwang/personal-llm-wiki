---
okf_version: "0.2"
type: "Pattern"
pattern_kind: "anti-pattern"
severity: "critical"
id: "pattern/zero-secret-persistence-and-observability"
slug: "zero-secret-persistence-and-observability"
title: "试调零明文凭证落盘与全副本可观测性防线"
description: "录制/回放工具严禁将明文 Token、Cookie 写入磁盘或日志；排查多副本服务指标时须核实覆盖全部副本，避免局部监控盲区。"
domain: "security-auth"
tags: ["anti-pattern", "critical", "security-auth"]
status: "active"
confidence: "high"
sources_count: 5
source_latest_at: "2026-12-16"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "exp:ops-experiences:EXP-GEN-20261204-01"
    title: "Pre 环境多副本指标需确认覆盖全部 3 个副本"
    date: "2026-12-04"
    kind: "experience_entry"
  - source_id: "exp:ops-experiences:EXP-GEN-20261204-02"
    title: "录制与试调接口禁止落盘明文 Token 或 Cookie"
    date: "2026-12-04"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-AUTO-001"
    title: "Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "aster:transformer-from-token-to-generation"
    title: "【AI概念学习】LLM 和 Transformer 基础知识"
    date: "2026-06-24"
    kind: "aster_post"
  - source_id: "exp:qa-experiences:EXP-GEN-007"
    title: "禁止把页面阻塞红字或接口关键配置为空默认归因于本地环境而跳过校验"
    date: "2026-12-03"
    kind: "experience_entry"
links: ["[[concept/security-and-sanitization|研发安全边界与敏感信息脱敏治理]]", "[[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# 试调零明文凭证落盘与全副本可观测性防线

> **卡片类型**：`反模式防线 (Anti-Pattern)` ｜ **风险等级**：`critical` ｜ **领域**：`权限模型与安全防线` ｜ **来源证据**：5 份

## 问题场景

开发调试面板录制 HTTP 流程，或在预发/生产多副本环境中查看 Prometheus 监控指标与 Webhook 投递状态。

## 根因剖析

把运行态鉴权头直接存入本地配置或经验包极易导致凭证泄露；排查指标时只看单实例或缺失副本聚合会把局部 OOM/超时掩盖掉。

## 解法要点与防线

- 录制、日志与知识蒸馏全链路内置脱敏过滤器，自动拦截 Authorization/Cookie/API Key/内网域名并输出审计计数；
- Webhook 等安全集成必须覆盖真签发、重读脱敏掩码与密钥轮换全周期验证；
- 多副本环境排障确认指标采集覆盖全部在线副本，不凭单节点正常下结论。

## 权衡取舍

- 脱敏后排障需依赖脱敏哈希或脱敏占位符对应关系，略微增加定位步骤；
- 但在安全合规与个人知识资产长期可移植性上收益远大于成本。

## PR 前自查清单

- [ ] 日志、录制产物与知识沉淀文件是否确保零明文 Token / Cookie / 内网域名落盘
- [ ] 多副本服务排障与压测是否确认监控指标覆盖了全部活跃副本

## 一线脱敏经验佐证

### Pre 环境多副本指标需确认覆盖全部 3 个副本

- **漏检/踩坑特征**：单次抓取 /prometheus 只命中 1 个 Pod，容易漏掉其余副本上的局部 5xx 或内存飙升。
- **必查防线**：排查告警时先核对副本发现率 (replicasDiscovered/3)，必要时执行 ops_cli.py inspect 聚合确认。

### 录制与试调接口禁止落盘明文 Token 或 Cookie

- **漏检/踩坑特征**：直接保存带 Authorization / Cookie 的调试请求到共享剧本，导致凭证泄漏进 Git。
- **必查防线**：共享剧本只保留脱敏占位或运行时注入 Header，个人临时剧本统一放入 flows/local/。

### Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递

- **漏检/踩坑特征**：AUTO-02 对 webhookUrl 使用 if 条件跳过，AUTO-05 未在 UI 新建保存 Webhook 规则，导致后端 WebhookCallbackUrls 丢弃 task-ai.webhook-base-url 兼容和前端签发弹窗 z-index 遮挡两个缺陷同时漏测
- **必查防线**：AUTO-02 强断言 /rules/query 返回合法 http(s)://.../webhooks 且 GET /rules/{id}/webhook-url 创建与轮换前后均返回准确解密 URL；AUTO-05 严禁出现「当前环境无法签发 Webhook 地址」红字，并在 UI 走通新建保存 → 签发弹窗 elementFromPoint 校验 → 重开编辑「复制 URL / 签发新 URL」就绪 → 轮换后旧 URL 401 / 新 URL 202 真触发任务更新

### 禁止把页面阻塞红字或接口关键配置为空默认归因于本地环境而跳过校验

- **漏检/踩坑特征**：看到表单红字「当前环境无法签发 Webhook 地址。」以及接口返回 webhookUrl: null 时，未核查后端配置与源码即主观认定为本地未配置，并在脚本中写 if (queryMeta.webhookUrl) 默默跳过断言，导致漏检配置键迁移丢回退的真实缺陷
- **必查防线**：审图与写断言时，页面出现任何红色阻塞提示（如 [role=alert]、*-issue）或核心能力开关/URL 字段返回 null，必须立刻追查后端读取键与环境配置源码，禁止写 if (meta.xxx) 静默跳过；确属环境缺口必须有配置实锤证据并显式标注

## 关联概念

- [[concept/security-and-sanitization|研发安全边界与敏感信息脱敏治理]]
- [[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `exp:ops-experiences:EXP-GEN-20261204-01` | Pre 环境多副本指标需确认覆盖全部 3 个副本 | `experience_entry` | `2026-12-04` |
| `exp:ops-experiences:EXP-GEN-20261204-02` | 录制与试调接口禁止落盘明文 Token 或 Cookie | `experience_entry` | `2026-12-04` |
| `exp:qa-experiences:EXP-AUTO-001` | Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递 | `experience_entry` | `2026-12-03` |
| `aster:transformer-from-token-to-generation` | 【AI概念学习】LLM 和 Transformer 基础知识 | `aster_post` | `2026-06-24` |
| `exp:qa-experiences:EXP-GEN-007` | 禁止把页面阻塞红字或接口关键配置为空默认归因于本地环境而跳过校验 | `experience_entry` | `2026-12-03` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
