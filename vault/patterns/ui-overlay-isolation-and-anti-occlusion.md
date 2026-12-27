---
okf_version: "0.2"
type: "Pattern"
pattern_kind: "anti-pattern"
severity: "critical"
id: "pattern/ui-overlay-isolation-and-anti-occlusion"
slug: "ui-overlay-isolation-and-anti-occlusion"
title: "浮层作用域隔离、防遮挡与孤儿菜单治理模式"
description: "针对复杂工作台弹窗、右键菜单与二级弹层，强制做作用域隔离、z-index 层级验证和 elementFromPoint 防遮挡断言。"
domain: "frontend-ui"
tags: ["anti-pattern", "critical", "frontend-ui"]
status: "active"
confidence: "high"
sources_count: 10
source_latest_at: "2026-12-04"
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "exp:qa-experiences:EXP-GEN-009"
    title: "设置弹窗等高层容器内弹出二级 ui-modal 时必须做 elementFromPoint 防遮挡断言"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-TEMP-20261204-01"
    title: "跨节点连续右键切换菜单时 nz-submenu 受控 signal 必须按菜单作用域隔离，防 (0,0) 孤儿浮层"
    date: "2026-12-04"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-002"
    title: "下拉选择框选中后必须断言浮层自动收起且未遮挡底部按钮"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-TEMP-20261203-01"
    title: "共享 nz-dropdown-menu 含 nz-submenu 会跨行串扰跳位，须改用 NzContextMenuService 与受控 nzOpen"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-001"
    title: "浮层内与底层主页面存在同名组件时必须限定浮层作用域"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-TPL-003"
    title: "模板工作台防撑满遮挡标题栏与内部 CDK 弹层 z-index 校验"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-AUTO-002"
    title: "自动化编辑器测试须处理 fieldset:disabled、CDK 浮层不滚动与任务抽屉更多菜单选择器"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-003"
    title: "点击右键菜单项打开新弹窗后原右键菜单必须自动关闭"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-004"
    title: "紧凑卡片底栏文字防重叠与弹窗内下拉防容器裁切"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-AUTO-001"
    title: "Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递"
    date: "2026-12-03"
    kind: "experience_entry"
links: ["[[concept/ui-overlay-and-layout|前端浮层生命周期、作用域隔离与防遮挡治理]]", "[[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# 浮层作用域隔离、防遮挡与孤儿菜单治理模式

> **卡片类型**：`反模式防线 (Anti-Pattern)` ｜ **风险等级**：`critical` ｜ **领域**：`前端交互与浮层治理` ｜ **来源证据**：10 份

## 问题场景

设置弹窗等高层容器中再弹出二级确认框，或侧边栏树节点连续右键切换带子菜单的上下文菜单。

## 根因剖析

共享下拉菜单实例或全局信号状态在跨节点切换时串扰，导致子菜单定位漂移到 (0,0) 成为孤儿浮层；固定层级 z-index 不当则导致二级弹层被父弹窗遮挡无法点击。

## 解法要点与防线

- 跨节点右键菜单改用受控服务实例化，将子菜单展开状态按菜单作用域严格隔离；
- 测试定位器必须限定在当前激活浮层容器内，禁止全局模糊匹配命中底层同名组件；
- 对高层弹窗内二级弹层强制执行 `elementFromPoint` 命中校验，验证用户真实可点；
- 选中下拉或点击右键项打开新弹窗后，断言旧浮层自动收起且无文字重叠或容器裁切。

## 权衡取舍

- 按作用域管理弹层实例需要显式清理生命周期，防止内存泄漏；
- 视觉与坐标断言对窗口尺寸敏感，应在固定视口下配合截图巡检。

## PR 前自查清单

- [ ] 高层弹窗内弹出二级浮层时是否校验 z-index 与 elementFromPoint 真实可点
- [ ] 多行/多节点右键子菜单是否按菜单作用域隔离状态，防止 (0,0) 孤儿浮层
- [ ] 浮层内操作选择器是否限定在弹层作用域内，选中后旧浮层是否自动关闭

## 一线脱敏经验佐证

### 设置弹窗等高层容器内弹出二级 ui-modal 时必须做 elementFromPoint 防遮挡断言

- **漏检/踩坑特征**：仅用 shown() 判断二级弹窗 DOM 存在或读取文本，未校验弹窗在视觉层级上是否被父级伪模态框（.settings-dialog-shell z-index:2000）覆盖，导致二级弹窗实际被埋在底层、用户看不见也点不到
- **必查防线**：在 .settings-dialog-shell 等高层容器内弹出任何 @workspace-platform/ui 二级浮层（.ui-modal-pane / .ui-dropdown-panel / .ui-select-panel）后，必须对核心内容与操作按钮执行 document.elementFromPoint(cx, cy) 命中校验，确认未被父弹窗遮挡，并核查 task-shell 对 .cdk-global-overlay-wrapper 的 z-index 降级未误伤 @workspace-platform/ui 弹层

### 跨节点连续右键切换菜单时 nz-submenu 受控 signal 必须按菜单作用域隔离，防 (0,0) 孤儿浮层

- **漏检/踩坑特征**：多个侧栏节点菜单（space<INTERNAL_API_ROUTE>）共用同一个 templateSubmenuOpen boolean signal，连续右键切换节点且未手动关闭前一个菜单时，新菜单或旧已销毁宿主触发子菜单打开并在视口左上角 (0,0) 残留孤儿二级浮层
- **必查防线**：桌面 E2E 连续右键切换 空间->项目->工作项 节点（中间不主动关闭）并悬停「模板 >」，断言全局可见 .pm-node-action-submenu-popup 严格为 1 个、坐标不在 (0,0) 左上角、文本匹配当前节点，且按 Esc 后所有主/子菜单全部清空

### 下拉选择框选中后必须断言浮层自动收起且未遮挡底部按钮

- **漏检/踩坑特征**：选中 .ui-select-option 后直接用 evaluate/click 提交，未检查下拉浮层是否残留并盖住整个弹窗底部区域
- **必查防线**：选择下拉项后断言 .ui-select-option / 下拉面板不可见，且提交按钮不被任何浮层遮挡；禁止用 JS 强点绕过遮挡

### 共享 nz-dropdown-menu 含 nz-submenu 会跨行串扰跳位，须改用 NzContextMenuService 与受控 nzOpen

- **漏检/踩坑特征**：多行侧栏树节点共享同一个 #spaceMenu/#folderMenu/#projectMenu 且内部含 nz-submenu，悬停子菜单时 isChildSubMenuOpen$ 广播给全部节点，导致浮层瞬间跳到底部行或关闭后残留二级浮层
- **必查防线**：侧栏节点菜单统一通过 NzContextMenuService 按锚点独立创建，并在悬停「模板」子菜单前后断言 .pm-node-action-menu 仅 1 个且边界框位移 < 6px；同时用 signal 受控 [nzOpen] 确保点击子菜单打开弹窗后主/子浮层全部消失

### 浮层内与底层主页面存在同名组件时必须限定浮层作用域

- **漏检/踩坑特征**：直接使用裸选择器（如 task-list-view / card-view）匹配到了浮层背后主页面的组件，导致点击或建任务落到了后台页面
- **必查防线**：所有弹窗、抽屉、沙箱工作台内的控件选择器必须以浮层根容器（如 [data-testid="template-edit-workspace"]）作为前缀作用域

## 关联概念

- [[concept/ui-overlay-and-layout|前端浮层生命周期、作用域隔离与防遮挡治理]]
- [[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `exp:qa-experiences:EXP-GEN-009` | 设置弹窗等高层容器内弹出二级 ui-modal 时必须做 elementFromPoint 防遮挡断言 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-TEMP-20261204-01` | 跨节点连续右键切换菜单时 nz-submenu 受控 signal 必须按菜单作用域隔离，防 (0,0) 孤儿浮层 | `experience_entry` | `2026-12-04` |
| `exp:qa-experiences:EXP-GEN-002` | 下拉选择框选中后必须断言浮层自动收起且未遮挡底部按钮 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-TEMP-20261203-01` | 共享 nz-dropdown-menu 含 nz-submenu 会跨行串扰跳位，须改用 NzContextMenuService 与受控 nzOpen | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-001` | 浮层内与底层主页面存在同名组件时必须限定浮层作用域 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-TPL-003` | 模板工作台防撑满遮挡标题栏与内部 CDK 弹层 z-index 校验 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-AUTO-002` | 自动化编辑器测试须处理 fieldset:disabled、CDK 浮层不滚动与任务抽屉更多菜单选择器 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-003` | 点击右键菜单项打开新弹窗后原右键菜单必须自动关闭 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-004` | 紧凑卡片底栏文字防重叠与弹窗内下拉防容器裁切 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-AUTO-001` | Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递 | `experience_entry` | `2026-12-03` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
