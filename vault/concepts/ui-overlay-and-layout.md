---
okf_version: "0.2"
type: "Concept"
id: "concept/ui-overlay-and-layout"
slug: "ui-overlay-and-layout"
title: "前端浮层生命周期、作用域隔离与防遮挡治理"
description: "复杂工作台 UI 的高频顽疾治理：高层弹窗内二级弹层 z-index 与 elementFromPoint 校验、右键菜单孤儿浮层隔离、容器防裁切与作用域限定选择器。"
domain: "frontend-ui"
tags: ["UI", "Overlay", "z-index", "前端治理"]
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
  - source_id: "exp:qa-experiences:EXP-GEN-002"
    title: "下拉选择框选中后必须断言浮层自动收起且未遮挡底部按钮"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-TEMP-20261204-01"
    title: "跨节点连续右键切换菜单时 nz-submenu 受控 signal 必须按菜单作用域隔离，防 (0,0) 孤儿浮层"
    date: "2026-12-04"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-TPL-003"
    title: "模板工作台防撑满遮挡标题栏与内部 CDK 弹层 z-index 校验"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-TEMP-20261203-01"
    title: "共享 nz-dropdown-menu 含 nz-submenu 会跨行串扰跳位，须改用 NzContextMenuService 与受控 nzOpen"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-GEN-004"
    title: "紧凑卡片底栏文字防重叠与弹窗内下拉防容器裁切"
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
  - source_id: "exp:qa-experiences:EXP-GEN-001"
    title: "浮层内与底层主页面存在同名组件时必须限定浮层作用域"
    date: "2026-12-03"
    kind: "experience_entry"
  - source_id: "exp:qa-experiences:EXP-AUTO-001"
    title: "Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递"
    date: "2026-12-03"
    kind: "experience_entry"
links: ["[[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]", "[[pattern/ui-overlay-isolation-and-anti-occlusion|浮层作用域隔离、防遮挡与孤儿菜单治理模式]]", "[[decision/adr-anti-bypass-high-fidelity-qa|ADR：自动化验收坚持 UI 真实闭环与 Anti-Bypass 零妥协原则]]"]
managed_by: "auto"
locked: false
---

<!-- WIKI:AUTO:START -->
# 前端浮层生命周期、作用域隔离与防遮挡治理

> **领域**：`前端交互与浮层治理` ｜ **状态**：`active` ｜ **信任等级**：`high` ｜ **支撑来源**：10 份 ｜ **最近活跃**：`2026-12-04`

## 核心定义与边界

复杂工作台 UI 的高频顽疾治理：高层弹窗内二级弹层 z-index 与 elementFromPoint 校验、右键菜单孤儿浮层隔离、容器防裁切与作用域限定选择器。

## 实践边界与关键取舍

- 设置弹窗等高层容器内弹出二级 ui-modal 时必须做 elementFromPoint 防遮挡断言
- 选择下拉项后断言 .ui-select-option / 下拉面板不可见，且提交按钮不被任何浮层遮挡；禁止用 JS 强点绕过遮挡
- 跨节点连续右键切换菜单时 nz-submenu 受控 signal 必须按菜单作用域隔离，防 (0,0) 孤儿浮层
- 侧栏节点菜单统一通过 NzContextMenuService 按锚点独立创建，并在悬停「模板」子菜单前后断言 .pm-node-action-menu 仅 1 个且边界框位移 < 6px；同时用 signal 受控 [nzOpen] 确保点击子菜单打开弹窗后主/子浮层全部消失
- 仅验证元素存在于 DOM 或文本包含关键词，未通过边界框与审图检查文字重叠或被弹窗 overflow 裁切
- 校验紧凑卡片左右元信息 getBoundingClientRect() 无交叠；校验弹窗内展开下拉菜单的末项可见且不被父容器裁切；报通过前必须人工/多模态审看关键截图

## 个人认知与实践演进时间线

- `2026-12-03` **浮层内与底层主页面存在同名组件时必须限定浮层作用域** (`experience_entry`) — 所有弹窗、抽屉、沙箱工作台内的控件选择器必须以浮层根容器（如 [data-testid="template-edit-workspace"]）作为前缀作用域
- `2026-12-03` **下拉选择框选中后必须断言浮层自动收起且未遮挡底部按钮** (`experience_entry`) — 选择下拉项后断言 .ui-select-option / 下拉面板不可见，且提交按钮不被任何浮层遮挡；禁止用 JS 强点绕过遮挡
- `2026-12-03` **点击右键菜单项打开新弹窗后原右键菜单必须自动关闭** (`experience_entry`) — 由右键菜单触发任意模态框/抽屉后，断言原右键菜单（如 .pm-node-action-menu）已关闭不可见
- `2026-12-03` **紧凑卡片底栏文字防重叠与弹窗内下拉防容器裁切** (`experience_entry`) — 校验紧凑卡片左右元信息 getBoundingClientRect() 无交叠；校验弹窗内展开下拉菜单的末项可见且不被父容器裁切；报通过前必须人工/多模态审看关键截图
- `2026-12-03` **设置弹窗等高层容器内弹出二级 ui-modal 时必须做 elementFromPoint 防遮挡断言** (`experience_entry`) — 在 .settings-dialog-shell 等高层容器内弹出任何 @workspace-platform/ui 二级浮层（.ui-modal-pane / .ui-dropdown-panel / .ui-sele
- `2026-12-03` **共享 nz-dropdown-menu 含 nz-submenu 会跨行串扰跳位，须改用 NzContextMenuService 与受控 nzOpen** (`experience_entry`) — 侧栏节点菜单统一通过 NzContextMenuService 按锚点独立创建，并在悬停「模板」子菜单前后断言 .pm-node-action-menu 仅 1 个且边界框位移 < 6px；同时用 signal 受控 [
- `2026-12-03` **模板工作台防撑满遮挡标题栏与内部 CDK 弹层 z-index 校验** (`experience_entry`) — 打开编辑工作台后断言 .tew 的 top >= 36 且宽高小于视口留白；验证工作台内分组下拉、另存为新视图菜单及取消确认框均可正常浮于工作台之上
- `2026-12-04` **跨节点连续右键切换菜单时 nz-submenu 受控 signal 必须按菜单作用域隔离，防 (0,0) 孤儿浮层** (`experience_entry`) — 桌面 E2E 连续右键切换 空间->项目->工作项 节点（中间不主动关闭）并悬停「模板 >」，断言全局可见 .pm-node-action-submenu-popup 严格为 1 个、坐标不在 (0,0) 左上角、文本匹

## 双向关联网络

### 关联工程模式与反模式

- [[pattern/ui-overlay-isolation-and-anti-occlusion|浮层作用域隔离、防遮挡与孤儿菜单治理模式]]

### 关联架构决策（ADR）

- [[decision/adr-anti-bypass-high-fidelity-qa|ADR：自动化验收坚持 UI 真实闭环与 Anti-Bypass 零妥协原则]]

### 相邻概念节点

- [[concept/e2e-and-contract-testing|桌面/Web E2E、契约测试与 k6 性能门禁]]

## 来源溯源 (Provenance)

| 来源 ID | 标题 | 类型 | 日期 |
|---|---|---|---|
| `exp:qa-experiences:EXP-GEN-009` | 设置弹窗等高层容器内弹出二级 ui-modal 时必须做 elementFromPoint 防遮挡断言 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-002` | 下拉选择框选中后必须断言浮层自动收起且未遮挡底部按钮 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-TEMP-20261204-01` | 跨节点连续右键切换菜单时 nz-submenu 受控 signal 必须按菜单作用域隔离，防 (0,0) 孤儿浮层 | `experience_entry` | `2026-12-04` |
| `exp:qa-experiences:EXP-TPL-003` | 模板工作台防撑满遮挡标题栏与内部 CDK 弹层 z-index 校验 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-TEMP-20261203-01` | 共享 nz-dropdown-menu 含 nz-submenu 会跨行串扰跳位，须改用 NzContextMenuService 与受控 nzOpen | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-004` | 紧凑卡片底栏文字防重叠与弹窗内下拉防容器裁切 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-AUTO-002` | 自动化编辑器测试须处理 fieldset:disabled、CDK 浮层不滚动与任务抽屉更多菜单选择器 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-003` | 点击右键菜单项打开新弹窗后原右键菜单必须自动关闭 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-GEN-001` | 浮层内与底层主页面存在同名组件时必须限定浮层作用域 | `experience_entry` | `2026-12-03` |
| `exp:qa-experiences:EXP-AUTO-001` | Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递 | `experience_entry` | `2026-12-03` |
<!-- WIKI:AUTO:END -->

<!-- WIKI:HUMAN:START -->
<!-- 在此区块自由补充个人笔记、修订意见或实践批注；重新编译时引擎会自动保留此区块内容。 -->
<!-- WIKI:HUMAN:END -->
