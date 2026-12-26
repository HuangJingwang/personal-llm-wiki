---
okf_version: "0.2"
type: "Checklist"
id: "checklist/pitfalls-all"
slug: "pitfalls-all"
title: "PR 前领域反模式与避坑自查清单（全领域）"
description: "汇总 49 条来自历史故障、脱敏经验包与工程模式的 PR 前可勾选检查项。"
domain: "general-engineering"
tags: ["避坑清单", "PR自查", "Anti-Pattern", "all"]
status: "active"
confidence: "high"
sources_count: 36
updated_at: "2026-12-27"
last_verified: "2026-12-27"
provenance:
  - source_id: "exp:ops-experiences:EXP-GEN-20261216-01"
    title: "[自愈沉淀] [CONTRACT-CHECK] Angular 会议模块结构校验 (check-meeting-structure) ("
    date: "2026-12-16"
    kind: "experience_entry"
  - source_id: "exp:ops-experiences:EXP-GEN-20261213-01"
    title: "[自愈沉淀] [CONTRACT-CHECK] Angular 定向 Jest 契约单测 (12 套件)"
    date: "2026-12-13"
    kind: "experience_entry"
  - source_id: "exp:ops-experiences:EXP-MEET-20261213-01"
    title: "[自愈沉淀] [CONTRACT-CHECK] Angular 定向 Jest 契约单测 (4 套件)"
    date: "2026-12-13"
    kind: "experience_entry"
  - source_id: "exp:ops-experiences:EXP-MEET-20261209-01"
    title: "读书会 Pipecat AI 串场播报埋点与排障要点"
    date: "2026-12-09"
    kind: "experience_entry"
  - source_id: "exp:ops-experiences:EXP-GEN-20261204-01"
    title: "Pre 环境多副本指标需确认覆盖全部 3 个副本"
    date: "2026-12-04"
    kind: "experience_entry"
  - source_id: "exp:ops-experiences:EXP-GEN-20261204-02"
    title: "录制与试调接口禁止落盘明文 Token 或 Cookie"
    date: "2026-12-04"
    kind: "experience_entry"
links: ["[[pattern/ui-overlay-isolation-and-anti-occlusion|浮层作用域隔离、防遮挡与孤儿菜单治理模式]]", "[[pattern/anti-bypass-high-fidelity-testing|Anti-Bypass 防绕过与高保真端到端验证模式]]", "[[pattern/websocket-resync-and-multinode-governance|WebSocket 多节点路由治理与 topicVersion 断线补偿模式]]", "[[pattern/foreground-background-separation|前后台分离与异步记忆编排模式]]", "[[pattern/llm-structured-output-resilience|LLM 结构化输出容错、条目级降级与确定性 Grounding]]", "[[pattern/zero-secret-persistence-and-observability|试调零明文凭证落盘与全副本可观测性防线]]", "[[pattern/transaction-es-consistency-and-projection|事务内禁用 ES 读后写与跨视图投影一致校验]]", "[[pattern/write-once-idempotent-tool-retry|Agent 工具调用超时与 Write-Once 幂等重试模式]]", "[[pattern/event-driven-multimodal-screen-sampling|事件驱动的多模态共享屏幕采集与防抖抽帧模式]]"]
---

# PR 前领域反模式与避坑自查清单（全领域）

> **覆盖范围**：`全领域` ｜ **可勾选检查项**：49 条 ｜ **关联工程模式**：9 份 ｜ **生成日期**：`2026-12-27`

使用方式：提 PR 或合入关键架构改动前，按受影响领域勾选对应条目；`[CRITICAL]` 项一票否决，严禁绕过。

## 自动化测试、Evals 与质量门禁 (`testing-qa` · 16 项)

- [ ] `[CRITICAL]` 核心写流程测试是否在 UI 端完整走完保存与确认闭环而非 API 直调替代  — *依据：[[pattern/anti-bypass-high-fidelity-testing|Anti-Bypass 防绕过与高保真端到端验证模式]]*
- [ ] `[CRITICAL]` 遇到页面错误红字、ES 搜索未命中或关键配置为空时是否直接暴露失败而非绕过  — *依据：[[pattern/anti-bypass-high-fidelity-testing|Anti-Bypass 防绕过与高保真端到端验证模式]]*
- [ ] `[CRITICAL]` 新增自动化测试是否遵守测试数据隔离与清理契约  — *依据：[[pattern/anti-bypass-high-fidelity-testing|Anti-Bypass 防绕过与高保真端到端验证模式]]*
- [ ] `[CRITICAL]` **Webhook 规则必须强断言环境 webhookUrl 非空并走通 UI 签发、重读、轮换与真投递**：AUTO-02 强断言 /rules/query 返回合法 http(s)://.../webhooks 且 GET /rules/{id}/webhook-url 创建与轮换前后均返回准确解密 URL；AUTO-05 严禁出现「当前环境无法签发 Webhook 地址」红字，并在 UI 走通新建保存 → 签发弹窗 elementFr...  — *依据：`exp:qa-experiences:EXP-AUTO-001`*
- [ ] `[CRITICAL]` **禁止把页面阻塞红字或接口关键配置为空默认归因于本地环境而跳过校验**：审图与写断言时，页面出现任何红色阻塞提示（如 [role=alert]、*-issue）或核心能力开关/URL 字段返回 null，必须立刻追查后端读取键与环境配置源码，禁止写 if (meta.xxx) 静默跳过；确属环境缺口必须有配置实锤证据并显式标注  — *依据：`exp:qa-experiences:EXP-GEN-007`*
- [ ] `[CRITICAL]` **设置弹窗等高层容器内弹出二级 ui-modal 时必须做 elementFromPoint 防遮挡断言**：在 .settings-dialog-shell 等高层容器内弹出任何 @workspace-platform/ui 二级浮层（.ui-modal-pane / .ui-dropdown-panel / .ui-select-panel）后，必须对核心内容与操作按钮执行 document.elementFromPoint(cx, c...  — *依据：`exp:qa-experiences:EXP-GEN-009`*
- [ ] `[HIGH]` **所有新增桌面 Runner 必须强制接入 --keep-test-data 保留测试数据契约**：新增任何 runner/*.mjs 必须复用 runner/lib/keep-test-data.mjs（KEEP_TEST_DATA_ARG_OPTION、isKeepTestDataEnabled、runCleanupOrPreserve）：parseArgs 接受 --keep-test-data，report 写入 keep...  — *依据：`exp:qa-experiences:EXP-GEN-20261204-01`*
- [ ] `[HIGH]` **跨节点连续右键切换菜单时 nz-submenu 受控 signal 必须按菜单作用域隔离，防 (0,0) 孤儿浮层**：桌面 E2E 连续右键切换 空间->项目->工作项 节点（中间不主动关闭）并悬停「模板 >」，断言全局可见 .pm-node-action-submenu-popup 严格为 1 个、坐标不在 (0,0) 左上角、文本匹配当前节点，且按 Esc 后所有主/子菜单全部清空  — *依据：`exp:qa-experiences:EXP-TEMP-20261204-01`*
- [ ] `[HIGH]` **自动化编辑器测试须处理 fieldset:disabled、CDK 浮层不滚动与任务抽屉更多菜单选择器**：clickable() 必须包含 !e.matches(':disabled')；click() 不得对 .cdk-overlay-pane 内元素执行 scrollIntoView；打开任务级自动化走 task-list-table .cu-task-row[data-task-id] button.cu-task-title -...  — *依据：`exp:qa-experiences:EXP-AUTO-002`*
- [ ] `[HIGH]` **浮层内与底层主页面存在同名组件时必须限定浮层作用域**：所有弹窗、抽屉、沙箱工作台内的控件选择器必须以浮层根容器（如 [data-testid="template-edit-workspace"]）作为前缀作用域  — *依据：`exp:qa-experiences:EXP-GEN-001`*
- [ ] `[HIGH]` **下拉选择框选中后必须断言浮层自动收起且未遮挡底部按钮**：选择下拉项后断言 .ui-select-option / 下拉面板不可见，且提交按钮不被任何浮层遮挡；禁止用 JS 强点绕过遮挡  — *依据：`exp:qa-experiences:EXP-GEN-002`*
- [ ] `[HIGH]` **点击右键菜单项打开新弹窗后原右键菜单必须自动关闭**：由右键菜单触发任意模态框/抽屉后，断言原右键菜单（如 .pm-node-action-menu）已关闭不可见  — *依据：`exp:qa-experiences:EXP-GEN-003`*
- [ ] `[HIGH]` **新建数据后 ES 关键词检索未命中时禁止默默换接口绕过**：若业务支持新建后立即搜索，必须显式断言 keyword 检索命中（或明确记录 ES 延迟/缺降级为缺陷），不得用无 keyword 列表冒充搜索功能通过  — *依据：`exp:qa-experiences:EXP-GEN-006`*
- [ ] `[HIGH]` **共享 nz-dropdown-menu 含 nz-submenu 会跨行串扰跳位，须改用 NzContextMenuService 与受控 nzOpen**：侧栏节点菜单统一通过 NzContextMenuService 按锚点独立创建，并在悬停「模板」子菜单前后断言 .pm-node-action-menu 仅 1 个且边界框位移 < 6px；同时用 signal 受控 [nzOpen] 确保点击子菜单打开弹窗后主/子浮层全部消失  — *依据：`exp:qa-experiences:EXP-TEMP-20261203-01`*
- [ ] `[HIGH]` **Apply/Snapshot 全配置矩阵必须覆盖正向写入、反向排除与前后端联动边界**：在 Apifox（9100914）和桌面 E2E 中同时验证 UI 开关联动（fields=OFF 降为 8/9 且隐藏字段策略、tree=OFF 禁用属性下拉并隐藏日期处理）、R1-R5 独立业务回读（关闭项绝不落库、开启项精确落库）以及 409 幂等/乐观锁边界  — *依据：`exp:qa-experiences:EXP-TEMP-20261203-02`*
- [ ] `[HIGH]` **模板工作台防撑满遮挡标题栏与内部 CDK 弹层 z-index 校验**：打开编辑工作台后断言 .tew 的 top >= 36 且宽高小于视口留白；验证工作台内分组下拉、另存为新视图菜单及取消确认框均可正常浮于工作台之上  — *依据：`exp:qa-experiences:EXP-TPL-003`*

## AI Agent 与多模态系统 (`ai-agent` · 11 项)

- [ ] `[CRITICAL]` 所有写类 Agent Tool 是否具备幂等键或唯一约束防止重试重复写入  — *依据：[[pattern/write-once-idempotent-tool-retry|Agent 工具调用超时与 Write-Once 幂等重试模式]]*
- [ ] `[CRITICAL]` 超时后是否先回查状态/返回明确不确定语义，而不是盲目重放写请求  — *依据：[[pattern/write-once-idempotent-tool-retry|Agent 工具调用超时与 Write-Once 幂等重试模式]]*
- [ ] `[HIGH]` 确认实时响应链路未同步阻塞在慢速 LLM 总结或外部写接口上  — *依据：[[pattern/foreground-background-separation|前后台分离与异步记忆编排模式]]*
- [ ] `[HIGH]` 后台异步写回状态时携带会话/版本号，防止陈旧任务覆盖最新上下文  — *依据：[[pattern/foreground-background-separation|前后台分离与异步记忆编排模式]]*
- [ ] `[HIGH]` 模型结构化输出是否兼容 HTTP 200 invalid_json 降级与单次纠偏重试  — *依据：[[pattern/llm-structured-output-resilience|LLM 结构化输出容错、条目级降级与确定性 Grounding]]*
- [ ] `[HIGH]` 是否存在把整份成果直接丢弃的过严校验，是否已改为条目级优雅裁剪  — *依据：[[pattern/llm-structured-output-resilience|LLM 结构化输出容错、条目级降级与确定性 Grounding]]*
- [ ] `[HIGH]` 是否避免使用脆弱正则做语义裁判，改用确定性引用 Grounding 与 Evals 验证  — *依据：[[pattern/llm-structured-output-resilience|LLM 结构化输出容错、条目级降级与确定性 Grounding]]*
- [ ] `[HIGH]` 多模态屏幕采集是否过滤了字幕区域噪点并等待滚动稳定后再抓帧  — *依据：[[pattern/event-driven-multimodal-screen-sampling|事件驱动的多模态共享屏幕采集与防抖抽帧模式]]*
- [ ] `[HIGH]` 图像上传/视觉推理超时是否与主文本理解链路解耦避免级联超时  — *依据：[[pattern/event-driven-multimodal-screen-sampling|事件驱动的多模态共享屏幕采集与防抖抽帧模式]]*
- [ ] `[HIGH]` **紧凑卡片底栏文字防重叠与弹窗内下拉防容器裁切**：校验紧凑卡片左右元信息 getBoundingClientRect() 无交叠；校验弹窗内展开下拉菜单的末项可见且不被父容器裁切；报通过前必须人工/多模态审看关键截图  — *依据：`exp:qa-experiences:EXP-GEN-004`*
- [ ] `[MEDIUM]` **读书会 Pipecat AI 串场播报埋点与排障要点**：核对会议模块「读书会 AI 语音串场链路」卡片的 meeting_reading_ai_transitions_total{status} 与 dispatch 耗时，必要时按 W3C traceparent 串联 Pipecat reading_host.transition / script_generate / tts_pla...  — *依据：`exp:ops-experiences:EXP-MEET-20261209-01`*

## 前端交互与浮层治理 (`frontend-ui` · 7 项)

- [ ] `[CRITICAL]` 高层弹窗内弹出二级浮层时是否校验 z-index 与 elementFromPoint 真实可点  — *依据：[[pattern/ui-overlay-isolation-and-anti-occlusion|浮层作用域隔离、防遮挡与孤儿菜单治理模式]]*
- [ ] `[CRITICAL]` 多行/多节点右键子菜单是否按菜单作用域隔离状态，防止 (0,0) 孤儿浮层  — *依据：[[pattern/ui-overlay-isolation-and-anti-occlusion|浮层作用域隔离、防遮挡与孤儿菜单治理模式]]*
- [ ] `[CRITICAL]` 浮层内操作选择器是否限定在弹层作用域内，选中后旧浮层是否自动关闭  — *依据：[[pattern/ui-overlay-isolation-and-anti-occlusion|浮层作用域隔离、防遮挡与孤儿菜单治理模式]]*
- [ ] `[HIGH]` **[自愈沉淀] [CONTRACT-CHECK] Angular 会议模块结构校验 (check-meeting-structure) (**：回归验证命令: node scripts/check-package-boundaries.mjs  — *依据：`exp:ops-experiences:EXP-GEN-20261216-01`*
- [ ] `[HIGH]` **任务自动化真触发与详情回读需区分父子任务进度约束及 /task/detail 必填参数**：验证 UPDATE_TASK_FIELDS 修改 progress 的真触发用例必须投递无子任务的叶任务，且回读 <INTERNAL_API_ROUTE> 须传完整 { id, workItemId, queryType: "detail", tableName: "task_v3" }；同时覆盖 D09 删除/切换 $null 条...  — *依据：`exp:qa-experiences:EXP-AUTO-003`*
- [ ] `[HIGH]` **写操作落库后必须跨视图核对列表投影与侧栏聚合计数**：批量创建/套用数据后，同时回读详情接口、列表投影接口（如 <INTERNAL_API_ROUTE>）及目录树接口（<INTERNAL_API_ROUTE>），确认进度、状态与 metricValue 计数非 0 且一致  — *依据：`exp:qa-experiences:EXP-GEN-005`*
- [ ] `[HIGH]` **套用模板创建工作项后必须核验无重复默认视图标签**：套用空间/项目/工作项模板后调用 <INTERNAL_API_ROUTE>，断言不出现两套重复的「列表 / 看板 / 甘特图」，且模板自定义视图的 pin 与 config.groupBy 完整落库  — *依据：`exp:qa-experiences:EXP-TPL-001`*

## 权限模型与安全防线 (`security-auth` · 7 项)

- [ ] `[CRITICAL]` 日志、录制产物与知识沉淀文件是否确保零明文 Token / Cookie / 内网域名落盘  — *依据：[[pattern/zero-secret-persistence-and-observability|试调零明文凭证落盘与全副本可观测性防线]]*
- [ ] `[CRITICAL]` 多副本服务排障与压测是否确认监控指标覆盖了全部活跃副本  — *依据：[[pattern/zero-secret-persistence-and-observability|试调零明文凭证落盘与全副本可观测性防线]]*
- [ ] `[HIGH]` **Pre 环境多副本指标需确认覆盖全部 3 个副本**：排查告警时先核对副本发现率 (replicasDiscovered/3)，必要时执行 ops_cli.py inspect 聚合确认。  — *依据：`exp:ops-experiences:EXP-GEN-20261204-01`*
- [ ] `[HIGH]` **录制与试调接口禁止落盘明文 Token 或 Cookie**：共享剧本只保留脱敏占位或运行时注入 Header，个人临时剧本统一放入 flows/local/。  — *依据：`exp:ops-experiences:EXP-GEN-20261204-02`*
- [ ] `[HIGH]` **事务内先查后改同表必须统一绑定 .dsl(getDsl()) 与 .useEs(false)，防止 ES 延迟漏查与自死锁**：同一数据库事务内执行的 Repository 读写方法（findByWorkItemId/findByNode/save/update/create/batchSave）必须全部显式绑定 .dsl(getDsl()) 且写后即读强制 .useEs(false)  — *依据：`exp:qa-experiences:EXP-TEMP-20261203-03`*
- [ ] `[HIGH]` **任务快照必须核验子任务完整保留且富文本描述无转义污染**：对含子任务和富文本描述的任务执行 <INTERNAL_API_ROUTE> 后，调用 /detail 精确校验 content.nodes[0].children 包含全部子任务，且 props.description 与原文完全一致不被反斜杠（如 \-）污染  — *依据：`exp:qa-experiences:EXP-TPL-002`*
- [ ] `[HIGH]` **套用与快照的 includedProperties 必须做反向排除断言且覆盖状态迁移真实任务**：显式传 includedProperties: ["priority"] 分别测试 snapshot 与 apply，断言未勾选的子任务/描述/标签/自定义字段均未写入；在有真实任务处于被删状态的工作项上测试 status replace 迁移并回读任务新状态  — *依据：`exp:qa-experiences:EXP-TPL-004`*

## 高并发后端与分布式基础 (`backend-distributed` · 5 项)

- [ ] `[CRITICAL]` 事务内先查后改同表是否复用同一事务连接并禁用 ES 近实时查询  — *依据：[[pattern/transaction-es-consistency-and-projection|事务内禁用 ES 读后写与跨视图投影一致校验]]*
- [ ] `[CRITICAL]` 写接口变更后是否验证列表投影、详情回读与侧栏聚合计数三处一致  — *依据：[[pattern/transaction-es-consistency-and-projection|事务内禁用 ES 读后写与跨视图投影一致校验]]*
- [ ] `[CRITICAL]` 可选属性/开关矩阵是否包含反向排除（Negative Exclusion）断言  — *依据：[[pattern/transaction-es-consistency-and-projection|事务内禁用 ES 读后写与跨视图投影一致校验]]*
- [ ] `[HIGH]` 实时推送协议是否包含单调版本号或序列号支持断线增量补发  — *依据：[[pattern/websocket-resync-and-multinode-governance|WebSocket 多节点路由治理与 topicVersion 断线补偿模式]]*
- [ ] `[HIGH]` 重连缺口超过缓冲窗口时是否具备全量快照 Resync 兜底路径  — *依据：[[pattern/websocket-resync-and-multinode-governance|WebSocket 多节点路由治理与 topicVersion 断线补偿模式]]*

## 知识架构与 OKF / RAG (`knowledge-architecture` · 3 项)

- [ ] `[HIGH]` **[自愈沉淀] [CONTRACT-CHECK] Angular 定向 Jest 契约单测 (12 套件)**：回归验证命令: ./node_modules/.bin/jest --runInBand --no-coverage packages<INTERNAL_MODULE_PATH> packages<INTERNAL_MODULE_PATH> packages<INTERNAL_MODULE_PATH> packages<INTERN...  — *依据：`exp:ops-experiences:EXP-GEN-20261213-01`*
- [ ] `[HIGH]` **[自愈沉淀] [CONTRACT-CHECK] Angular 定向 Jest 契约单测 (4 套件)**：回归验证命令: ./node_modules/.bin/jest --runInBand --no-coverage packages<INTERNAL_MODULE_PATH>  — *依据：`exp:ops-experiences:EXP-MEET-20261213-01`*
- [ ] `[HIGH]` **核心写流程必须在 UI 端走完保存与二次弹窗闭环，禁止用 API 直调替代 UI 保存**：所有核心业务流（尤其依赖服务端下发元数据、签发密文/URL、或保存后弹出二次确认/结果弹窗的流程）必须在 UI 端完整执行「填写 → 断言保存按钮激活 → 真实点击保存 → 校验保存后弹窗/列表回读 → 重开编辑/轮换」闭环  — *依据：`exp:qa-experiences:EXP-GEN-008`*
