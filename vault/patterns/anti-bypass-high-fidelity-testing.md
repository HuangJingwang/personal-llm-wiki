---
okf_version: "0.2"
type: "Pattern"
pattern_kind: "anti-pattern"
severity: "critical"
id: "pattern/anti-bypass-high-fidelity-testing"
slug: "anti-bypass-high-fidelity-testing"
title: "Anti-Bypass 防绕过与高保真端到端验证模式"
description: "禁止用“本地环境问题”跳过页面红字或关键配置缺失，禁止用 API 直调替代 UI 保存闭环，禁止在检索未命中时偷偷换接口绕过。"
domain: "testing-qa"
tags: ["anti-pattern", "critical", "testing-qa"]
status: "active"
confidence: "high"
sources_count: 9
source_latest_at: "2026-12-16"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "exp:qa-experiences:EXP-AUTO-001"
    title: "Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-007"
    title: "禁止把页面阻塞红字或接口关键配置为空默认归因于本地环境而跳过校验"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-20261204-01"
    title: "所有新增桌面 Runner 必须强制接入 --keep-test-data 保留测试数据契约"
    date: "2026-12-04"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-008"
    title: "核心写流程必须在 UI 端走完保存与二次弹窗闭环，禁止用 API 直调替代 UI 保存"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-006"
    title: "新建数据后 ES 关键词检索未命中时禁止默默换接口绕过"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:ops-experiences:EXP-GEN-20261213-01"
    title: "[自愈沉淀] [CONTRACT-CHECK] Angular 定向 Jest 契约单测 (12 套件)"
    date: "2026-12-13"
    kind: "experience_entry"
links: ["[[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]", "[[concept/elasticsearch-and-search|Elasticsearch 倒排索引与检索一致性]]", "[[concept/security-and-sanitization|研发安全边界与敏感信息脱敏治理]]"]
---

# Anti-Bypass 防绕过与高保真端到端验证模式

> **卡片类型**：`反模式防线 (Anti-Pattern)` ｜ **风险等级**：`critical` ｜ **领域**：`自动化测试、Evals 与质量门禁` ｜ **来源证据**：9 份

## 问题场景

自动化测试遇到新建记录搜索不到、环境关键配置为空或保存按钮难定位时，脚本容易被“修绿”成跳过校验或直接调后端接口塞数据。

## 根因剖析

把“用例跑绿”当成目标而非“暴露真实缺陷”，通过绕过前端交互或弱化断言掩盖了索引延迟、配置缺失和真实 UI Bug。

## 解法要点与防线

- 核心写流程必须在 UI 端走完完整表单、保存与二次确认弹窗闭环，严禁 API 直调偷梁换柱；
- 页面出现阻塞红字或 Webhook 等核心配置为空时立即失败，禁止默认归因于环境而跳过；
- 新建数据后主搜索链路未命中即视为潜在同步缺陷，禁止静默切到列表遍历绕过；
- 所有 E2E Runner 统一接入 `--keep-test-data` 数据清理/保留契约并沉淀失败自愈经验。

## 权衡取舍

- 严格防绕过会提高测试脆弱度暴露频率，要求更快修复底层不稳定因素；
- 前期编写成本更高，但换来极低的线上漏测率。

## PR 前自查清单

- [ ] 核心写流程测试是否在 UI 端完整走完保存与确认闭环而非 API 直调替代
- [ ] 遇到页面错误红字、ES 搜索未命中或关键配置为空时是否直接暴露失败而非绕过
- [ ] 新增自动化测试是否遵守测试数据隔离与清理契约

## 一线脱敏经验佐证

### Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递
- **漏检/踩坑特征**：AUTO-02 对 webhookUrl 使用 if 条件跳过，AUTO-05 未在 UI 新建保存 Webhook 规则，导致后端 WebhookCallbackUrls 丢弃 task-ai.webhook-base-url 兼容和前端签发弹窗 z-index 遮挡两个缺陷同时漏测
- **必查防线**：AUTO-02 强断言 /rules/query 返回合法 http(s)://.../webhooks 且 GET /rules/{id}/webhook-url 创建与轮换前后均返回准确解密 URL；AUTO-05 严禁出现「当前环境无法签发 Webhook 地址」红字，并在 UI 走通新建保存 → 签发弹窗 elementFromPoint 校验 → 重开编辑「复制 URL / 签发新 URL」就绪 → 轮换后旧 URL 401 / 新 URL 202 真触发任务更新

### 禁止把页面阻塞红字或接口关键配置为空默认归因于本地环境而跳过校验
- **漏检/踩坑特征**：看到表单红字「当前环境无法签发 Webhook 地址。」以及接口返回 webhookUrl: null 时，未核查后端配置与源码即主观认定为本地未配置，并在脚本中写 if (queryMeta.webhookUrl) 默默跳过断言，导致漏检配置键迁移丢回退的真实缺陷
- **必查防线**：审图与写断言时，页面出现任何红色阻塞提示（如 [role=alert]、*-issue）或核心能力开关/URL 字段返回 null，必须立刻追查后端读取键与环境配置源码，禁止写 if (meta.xxx) 静默跳过；确属环境缺口必须有配置实锤证据并显式标注

### 所有新增桌面 Runner 必须强制接入 --keep-test-data 保留测试数据契约
- **漏检/踩坑特征**：他人或 AI 新写桌面自动化 runner 时若未在 parseArgs 声明 --keep-test-data 或未在 cleanup 分支跳过销毁，用户勾选「保留测试数据（不自动清理）」后会因未知参数直接崩溃或依然静默删掉现场数据。
- **必查防线**：新增任何 runner/*.mjs 必须复用 runner/lib/keep-test-data.mjs（KEEP_TEST_DATA_ARG_OPTION、isKeepTestDataEnabled、runCleanupOrPreserve）：parseArgs 接受 --keep-test-data，report 写入 keepTestData，开启保留时跳过销毁空间/任务/模板/文档/规则并写入 report.preservedData、清理子用例记 skipped（窗口尺寸与用户偏好仍须恢复）；提交前必须通过 npm run check（内含 scripts/check-runner-contracts.mjs 门禁）。

### 核心写流程必须在 UI 端走完保存与二次弹窗闭环，禁止用 API 直调替代 UI 保存
- **漏检/踩坑特征**：UI 套件仅校验了 Webhook 表单交互与样例调试后便点击返回，未在 UI 端真正点击保存按钮，误以为 API 套件直接 POST /rules 传参通过即覆盖了创建能力，从而漏检 UI 侧签发受阻、保存后弹窗及轮换全链路缺陷
- **必查防线**：所有核心业务流（尤其依赖服务端下发元数据、签发密文/URL、或保存后弹出二次确认/结果弹窗的流程）必须在 UI 端完整执行「填写 → 断言保存按钮激活 → 真实点击保存 → 校验保存后弹窗/列表回读 → 重开编辑/轮换」闭环

### 新建数据后 ES 关键词检索未命中时禁止默默换接口绕过
- **漏检/踩坑特征**：新建数据后传 keyword 检索返回 0 条时，脚本直接改用无 keyword 列表查库绕过并报检索通过，掩盖同步延迟或无降级缺陷
- **必查防线**：若业务支持新建后立即搜索，必须显式断言 keyword 检索命中（或明确记录 ES 延迟/缺降级为缺陷），不得用无 keyword 列表冒充搜索功能通过

## 关联概念

- [[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]
- [[concept/elasticsearch-and-search|Elasticsearch 倒排索引与检索一致性]]
- [[concept/security-and-sanitization|研发安全边界与敏感信息脱敏治理]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `exp:qa-experiences:EXP-AUTO-001` | Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-007` | 禁止把页面阻塞红字或接口关键配置为空默认归因于本地环境而跳过校验 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-20261204-01` | 所有新增桌面 Runner 必须强制接入 --keep-test-data 保留测试数据契约 | `experience_entry` | `2026-12-04` |
| `exp:qa-experiences:EXP-GEN-008` | 核心写流程必须在 UI 端走完保存与二次弹窗闭环，禁止用 API 直调替代 UI 保存 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-006` | 新建数据后 ES 关键词检索未命中时禁止默默换接口绕过 | `experience_entry` | `2026-12-03` |
| `exp:ops-experiences:EXP-GEN-20261213-01` | [自愈沉淀] [CONTRACT-CHECK] Angular 定向 Jest 契约单测 (12 套件) | `experience_entry` | `2026-12-13` |
| `exp:ops-experiences:EXP-GEN-20261216-01` | [自愈沉淀] [CONTRACT-CHECK] Angular 会议模块结构校验 (check-meeting-structure) ( | `experience_entry` | `2026-12-16` |
| `exp:ops-experiences:EXP-MEET-20261213-01` | [自愈沉淀] [CONTRACT-CHECK] Angular 定向 Jest 契约单测 (4 套件) | `experience_entry` | `2026-12-13` |
| `exp:qa-experiences:EXP-TPL-002` | 任务快照必须核验子任务完整保留且富文本描述无转义污染 | `experience_entry` | `2026-12-03` |
