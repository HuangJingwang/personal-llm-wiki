"""Blog Topic Gap Analyzer & Practical-Tech-Writing Outline Generator.

Cross-compares high-frequency recent engineering themes (using `git_theme_cluster`
only — eliminating 3x count inflation from 7d/30d rollups) + experience packs +
inbox notes against published Aster articles to surface high-leverage unwritten
blog topics.

Human-safety & consistency guarantees:
- NEVER pre-unlinks `vault/drafts/*.md`; preserves all `managed_by: human`,
  `locked: true`, or `managed_by: hybrid` drafts and any `HUMAN` notes blocks.
- Writes every generated draft atomically (`.tmp` + `os.replace`).
- Prunes stale `managed_by: auto` drafts ONLY after all new drafts succeed.
- Uses `store.replace_wiki_pages_by_types(("draft",), ...)` to eliminate SQLite
  ghost draft rows while indexing preserved human drafts.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from ..config import WikiConfig
from ..frontmatter import (
    atomic_write_text,
    build_page_record_from_disk,
    compose_partitioned_document,
    inspect_existing_vault_file,
)
from ..llm_client import OptionalLLMClient
from ..sanitizer import Sanitizer
from ..store import WikiStore, utc_now_iso
from ..taxonomy import (
    DOMAIN_LABELS,
    is_auto_command_noise,
    is_knowledge_source,
    match_score,
)


@dataclass(frozen=True)
class TopicCandidateSpec:
    slug: str
    title: str
    domain: str
    article_pattern: str
    evidence_keywords: Tuple[str, ...]
    aster_covered_keywords: Tuple[str, ...]
    adjacent_aster_keywords: Tuple[str, ...]
    alt_titles: Tuple[str, ...]
    reader_knows: str
    reader_missing: str
    reader_takeaway: str
    core_tension: str
    chapters: Tuple[Tuple[str, str, str], ...]
    diagram_specs: Tuple[str, ...]
    related_pages: Tuple[str, ...]


TOPIC_CANDIDATES: Tuple[TopicCandidateSpec, ...] = (
    TopicCandidateSpec(
        slug="llm-structured-output-grounding",
        title="strict json_schema 不是银弹：LLM 结构化输出容错与确定性 Grounding 实践",
        domain="ai-agent",
        article_pattern="业务实战 / 方案演进",
        evidence_keywords=(
            "json_schema",
            "invalid_json",
            "grounding",
            "自愈重试",
            "未转义引号",
            "优雅裁剪",
            "正则",
            "truncation",
            "backslash",
            "strict-schema",
            "outcomes",
        ),
        aster_covered_keywords=("json_schema", "invalid_json", "结构化输出容错", "后置正则"),
        adjacent_aster_keywords=("mapreduce", "mina-agent-architecture", "rag-to-okf-02"),
        alt_titles=(
            "开了 strict json_schema 还是解析失败：生产级 LLM 结构化输出容错与 Grounding 拆解",
            "从后置正则拦截到确定性 Grounding：会议 AI 结构化产出的演进复盘",
            "LLM 输出 200 invalid_json 怎么办？拆解降级回退、截断拆分与条目级优雅裁剪",
        ),
        reader_knows="读者熟悉 OpenAI/兼容网关的 JSON Mode 或 Structured Outputs，写过基础 Prompt 与 JSON 解析。",
        reader_missing="在多模型网关与长上下文生产链路里，strict schema 失效、超长截断、引号转义与后置正则误杀的真实机制与分层应对边界。",
        reader_takeaway="读完能区分协议层修复、条目级优雅降级与确定性 Grounding 三层职责，不再靠堆正则修补模型输出。",
        core_tension=(
            "业务端需要稳定可消费的结构化 JSON 与可核验的引用来源，但线上网关可能忽略 strict json_schema 返回 200 invalid_json、"
            "输出被 max_tokens 截断或带入未转义引号；而用后置正则充当语义裁判又会误杀合法口语概括。"
        ),
        chapters=(
            (
                "1. 问题现场：开了 strict json_schema，为什么还会拿到坏 JSON",
                "以同一笔会后成果请求贯穿全文，拆解 HTTP 200 invalid_json、字符串内逗号引号未转义、Markdown 反斜杠与输出截断四类真实失败形态。",
                "素材来自近期高频提交与随笔；动笔前补充脱敏后的代表性失败载荷样本（不含业务原话）。",
            ),
            (
                "2. 协议层防线：降级回退、定向修复与单次带反馈自愈重试",
                "说明如何在不无限放大延迟的前提下，先做确定性语法修复（引号/反斜杠），失败后再降级 schema 执行上限为 1 次的带错重试，并对超长任务按长度拆分。",
                "需明确重试上限=1 的延迟边界，以及“什么时候该重试、什么时候直接降级”的判定条件。",
            ),
            (
                "3. 为什么要删掉后置正则语义裁判，改做条目级优雅裁剪",
                "解释后置正则校验决议词、条件词和伪置信度门禁为何会导致高误杀率与维护熵增；展示单条瑕疵改做条目级裁剪 + 软告警的收益与代价。",
                "对照改前与改后的误拦截案例结构；未补跑全量对比统计前，不写精确百分比提升。",
            ),
            (
                "4. 确定性 Grounding：把来源引用和证据校验做成可回溯结构",
                "沿同一笔成果记录说明如何绑定显式引用标识（如 visualFrameIds、原话数字等价校验），同时把原始引用 ID 隔离在正文展示之外。",
                "串联下一篇自动化 Evals：放松正则硬拦后，质量回归交由离线评测集兜底。",
            ),
        ),
        diagram_specs=(
            "图 1（baoyu-infographic / craft-handmade）：《LLM 结构化输出四层容错管线》——要素：LLM 响应 → 语法定向修复 → strict schema 降级单次纠偏 → 长度拆分与条目级裁剪 → 确定性 Grounding 校验 → 结构化落盘。",
            "图 2（对比矩阵图）：《后置正则语义裁判 vs 确定性 Grounding + 条目级降级》——维度：误杀风险、维护成本、可解释性、回归依赖。",
        ),
        related_pages=(
            "concept/llm-structured-output-grounding",
            "pattern/llm-structured-output-resilience",
            "decision/adr-deterministic-grounding-over-post-regex",
        ),
    ),
    TopicCandidateSpec(
        slug="meeting-ai-evals-datasets-graders-replayer",
        title="从靠体感验收走向可回放闭环：AI 会议理解系统的 Evals 架构设计",
        domain="testing-qa",
        article_pattern="调研与落地历程博客",
        evidence_keywords=(
            "evals",
            "evaluation",
            "dataset",
            "grader",
            "judge",
            "replayer",
            "实测报告",
            "评测",
        ),
        aster_covered_keywords=("virtual replayer", "graders", "judges", "会议理解评测"),
        adjacent_aster_keywords=(
            "voice-agent-practice-04-testing-and-evaluation",
            "voice-model-comparison",
            "voice-benchmark",
        ),
        alt_titles=(
            "给复杂 AI 工作流建评测：Datasets、Graders、Judges 与 Virtual Replayer 怎样分工",
            "改一行 Prompt 怕炸掉十个场景？拆解会议 AI 离线可回放评测体系",
            "语音之外的评测难题：阶段纪要、问答与会后成果的自动化 Evals 落地实践",
        ),
        reader_knows="读者了解 Voice Agent 模拟用户评测或基础 LLM-as-a-Judge 概念，能跑通简单单轮问答打分。",
        reader_missing="多阶段、长时序、带多模态输入与结构化输出的 AI 系统，如何把回放、确定性规则评分器（Grader）与语义裁判（Judge）分层解耦。",
        reader_takeaway="读完能设计一套可本地复现、成本可控、区分确定性缺陷与语义退化的分层 Evals 流水线。",
        core_tension=(
            "Prompt、Schema 降级策略与视觉采集参数每天都在微调，靠人工重开一场 1 小时会议来验收既慢又不可复现；"
            "而全部交给 LLM Judge 打分又存在波动大、成本高、掩盖结构化硬错误的问题。"
        ),
        chapters=(
            (
                "1. 背景与边界：为什么单轮问答评测套不进长时序会议系统",
                "说明本文聚焦阶段纪要、会议问答与会后成果三类产物，和之前《让 AI 当测试用户》测语音交互的分工差异。",
                "显式关联已发布的 Voice Agent 评测文章，避免重复介绍通用概念。",
            ),
            (
                "2. 数据集与 Virtual Replayer：把真实长会议变成可重放输入流",
                "沿一场模拟会议事件流，解释事件切片、时序回放与脱敏样本构造，控制每次回归的外部变量一致。",
                "动笔前补充一组脱敏样本目录结构（JSONL schema）与单轮回放耗时实测数据。",
            ),
            (
                "3. Grader 与 Judge 分工：先过确定性硬门槛，再评语义质量",
                "明确格式合法性、引用存在性、未决条件禁词等交给零方差代码 Grader；完整度、摘要凝练度与覆盖率交给带评分细则的 Judge。",
                "交代 Judge 自身的一致性边界，避免把模型打分当成绝对真值。",
            ),
            (
                "4. 评测报告如何反哺迭代：从单轮全链路报告到回归门禁",
                "说明失败样本如何归类回流为新用例，以及研发期快速回归集与发版前全量集的成本取舍。",
                "列出尚未解决的缺口（如多模态截图语义自动打分成本）与下一步验证计划。",
            ),
        ),
        diagram_specs=(
            "图 1（baoyu-infographic / craft-handmade）：《会议 AI 分层 Evals 闭环》——要素：脱敏回放数据集 → Virtual Replayer 时序驱动 → 被测 AI 管线 → 代码 Grader（硬约束）+ LLM Judge（软质量）→ 差异报告与样本回流。",
            "图 2（结构分层图）：《Grader 与 Judge 职责边界表》——输入字段、判定确定性、耗时与适用缺陷类型。",
        ),
        related_pages=(
            "concept/llm-evaluation-and-replayer",
            "concept/llm-structured-output-grounding",
            "decision/adr-deterministic-grounding-over-post-regex",
        ),
    ),
    TopicCandidateSpec(
        slug="tx-es-consistency-and-projection-pitfalls",
        title="事务内先查后改踩出的自死锁与 ES 延迟坑：写后跨视图一致性实践",
        domain="backend-distributed",
        article_pattern="业务实战 / 故障复盘",
        evidence_keywords=(
            "jooq",
            "deadlock",
            "usees",
            "projection",
            "重复默认视图",
            "es 关键词检索",
            "跨视图",
            "includedproperties",
            "事务",
        ),
        aster_covered_keywords=("jooq", "自死锁", "usees", "跨视图投影"),
        adjacent_aster_keywords=("elasticsearch", "mongodb", "websocket-gateway-overhaul"),
        alt_titles=(
            "事务里查了 ES 再写库，为什么会出现重复记录和自死锁？",
            "接口返回 200 就算写成功了？后端多视图投影一致性与反向排除校验实战",
            "从一次重复默认视图排查讲起：事务上下文绑定、ES 延迟与写后多视图验证",
        ),
        reader_knows="读者熟悉关系型数据库事务、Elasticsearch 近实时特性和常规 CRUD 后端开发。",
        reader_missing="在「数据库事务 + ES 查询封装 + 多视图投影」共存的真实代码库里，一个默认走 ES 或另起连接的查询调用如何同时诱发漏查重复写与锁等待自死锁。",
        reader_takeaway="读完能建立事务内读写统一绑定、写后多视图核对与配置矩阵反向排除三道后端防线。",
        core_tension=(
            "为了查询提速，业务仓储层往往默认开启 ES 查询或在内部获取独立 DSL 连接；一旦该查询被放进「先查后改」的事务写链路里，"
            "就会出现 ES 近实时延迟导致漏查重复插入，或双连接竞争同一行锁引发自死锁。"
        ),
        chapters=(
            (
                "1. 故障现象：套用模板后出现重复默认视图，并发下偶发锁超时",
                "从最直观的现象切入，先排除前端重复提交，再沿一次模板套用请求定位到事务内的查询路径。",
                "素材源自脱敏经验包，动笔时用通用“工作项 + 默认视图”教学模型还原，不暴露具体内部表名。",
            ),
            (
                "2. 根因拆解：ES 近实时延迟与跨连接事务锁等待",
                "画清事务 T1 内部未提交写、独立连接 T2 读以及 ES refresh_interval 三者的时序错位，说明为什么单靠加唯一索引或重试治标不治本。",
                "给出精简伪代码对比错误写法与统一绑定当前事务上下文 + 显式禁用 ES 的正确写法。",
            ),
            (
                "3. 写后验证盲区：为什么单看写接口 200 远远不够",
                "讨论 CQRS/多视图投影系统中，详情接口、列表投影与侧栏聚合计数漂移的常见来源，以及开关参数（includedProperties）漏做反向排除带来的数据串扰。",
                "结合测试防线：写接口验收必须跨三类读视图核对 + 覆盖正向写入与反向排除矩阵。",
            ),
            (
                "4. PR 评审自查清单与架构边界",
                "把排查经验固化为 4 条可落地的 Code Review 检查项，并说明何时适合走主库强一致读、何时允许 ES 最终一致。",
                "附上可复用的 Anti-Pattern 检查条目，并与 Wiki 避坑清单联动。",
            ),
        ),
        diagram_specs=(
            "图 1（Mermaid 时序图 / baoyu-infographic）：《事务内先查后改的双重陷阱》——对比左侧“独立连接 + ES 延迟漏查/自死锁”与右侧“同一事务 DSL + 主库强一致读”。",
            "图 2（数据流图）：《写后跨视图三点核验模型》——主库写入 → 详情回读 / 列表投影 / 侧栏聚合计数。",
        ),
        related_pages=(
            "concept/database-tx-and-consistency",
            "concept/elasticsearch-and-search",
            "pattern/transaction-es-consistency-and-projection",
        ),
    ),
    TopicCandidateSpec(
        slug="anti-bypass-ui-overlay-e2e-engineering",
        title="复杂工作台自动化测试为什么总漏 Bug？浮层治理与 Anti-Bypass 实战",
        domain="testing-qa",
        article_pattern="业务实战 / 方案选型",
        evidence_keywords=(
            "anti-bypass",
            "elementfrompoint",
            "z-index",
            "nz-submenu",
            "孤儿浮层",
            "keep-test-data",
            "round-trip",
            "overlay",
            "selector-scope",
        ),
        aster_covered_keywords=("anti-bypass", "elementfrompoint", "孤儿浮层"),
        adjacent_aster_keywords=("voice-agent-practice-04-testing-and-evaluation", "agentic-self-heal"),
        alt_titles=(
            "用例全绿线上却点不了？复杂工作台浮层遮挡与 Anti-Bypass 测试纪律",
            "从 (0,0) 孤儿浮层到二级弹窗遮挡：桌面/Web UI 自动化高保真验收实践",
            "别再用 API 直调替 UI 测保存了：复杂前端 E2E 测试的 5 条防绕过红线",
        ),
        reader_knows="读者写过 Playwright/WebDriver 或前端组件测试，遇到过 E2E 用例脆弱、定位器误点或测试跑绿但线上报错。",
        reader_missing="在嵌套弹窗、受控右键子菜单与桌面端多容器环境下，为何常规 DOM `visible` 断言会放过遮挡与漂移，以及如何通过工程纪律杜绝测试绕过。",
        reader_takeaway="读完能立刻落地浮层作用域选择器、`elementFromPoint` 可点断言、受控菜单状态隔离和 Anti-Bypass 门禁。",
        core_tension=(
            "测试脚本一遇环境抖动或弹窗难定位，最容易滑向“调接口造完状态跳过 UI”“忽略页面红字”“用全局选择器蒙混过关”，"
            "最终制造出全绿却毫无防护力的虚假覆盖。"
        ),
        chapters=(
            (
                "1. 三个高频隐蔽前端坑：底层同名组件误点、二级弹窗遮挡与 (0,0) 孤儿浮层",
                "通过三类真实 UI 故障现象，解释为什么 `isVisible()` 为真不代表用户能点到。",
                "使用通用组件结构（如 Modal + Dropdown + ContextMenu）做脱敏复现说明。",
            ),
            (
                "2. 技术解法：作用域选择器、elementFromPoint 命中校验与菜单状态隔离",
                "给出可复用的前端架构修正（受控服务替代共享子菜单实例）与 E2E 断言封装思路。",
                "明确坐标命中校验对固定视口的依赖边界。",
            ),
            (
                "3. 流程防线：Anti-Bypass 原则与测试数据契约",
                "拆解为什么禁止跳过页面红字/空配置、禁止 ES 未命中静默换接口、禁止 API 直调替 UI 保存，以及统一数据保留/清理契约的价值。",
                "讨论高保真 E2E 维护成本与分层测试（契约单测 + UI 闭环）的平衡点。",
            ),
        ),
        diagram_specs=(
            "图 1（层级剖面图）：《高层容器内二级弹层 z-index 遮挡与 elementFromPoint 命中检测原理》。",
            "图 2（状态机图）：《跨节点右键子菜单作用域隔离状态流转》。",
        ),
        related_pages=(
            "concept/ui-overlay-and-layout",
            "concept/e2e-and-contract-testing",
            "pattern/ui-overlay-isolation-and-anti-occlusion",
            "pattern/anti-bypass-high-fidelity-testing",
        ),
    ),
    TopicCandidateSpec(
        slug="multimodal-screen-vision-scroll-settle",
        title="让 AI 看懂共享屏幕之后：字幕遮罩、滚动防抖与代表性配图选配",
        domain="ai-agent",
        article_pattern="调研与落地历程博客",
        evidence_keywords=(
            "scroll settle",
            "subtitle",
            "visualframe",
            "配图",
            "补图",
            "投屏视觉",
            "screenshot upload timeout",
            "vision",
        ),
        aster_covered_keywords=("scroll settle", "字幕遮罩", "代表性配图选配"),
        adjacent_aster_keywords=("video-collector-architecture", "mina-agent-architecture"),
        alt_titles=(
            "共享屏幕采集进阶：字幕遮罩、Scroll Settle 检测与会后成果自动配图",
            "截到图只是开始：多模态会议视觉链路如何去噪、解耦超时并选出最关键的一帧",
            "视频采集续篇：如何从上百张投屏截图里为会议纪要精准选配架构图与数据表",
        ),
        reader_knows="读者已看过前篇《让 Mina 看懂共享屏幕》，了解事件驱动采集优于死板定时截图的基本思想。",
        reader_missing="真正上线后，底部动态字幕触发伪变化、文档快速滚动抓到半截画面、截图上传拖慢语音链路、以及会后如何从大量帧里挑出配图的工程解法。",
        reader_takeaway="读完能把多模态屏幕链路拆成前端防噪采集、异步解耦上传与时间闭区间配图选配三个独立可调模块。",
        core_tension=(
            "采集阶段漏掉一页关键架构图会损失核心信息，但多传几十张字幕跳动或滚动过程帧又会拖垮推理成本并污染会后配图质量。"
        ),
        chapters=(
            (
                "1. 承接前篇：上线后才暴露的三类视觉噪声（字幕、滚动与上传超时）",
                "简短衔接《让 Mina 看懂共享屏幕》，直入真实会议里最常干扰画面变化的三个现象。",
                "不重复前篇基础采集原理，只补新增机制与关系。",
            ),
            (
                "2. 采集降噪：字幕遮罩（Subtitle Mask）与滚动稳定检测（Scroll Settle）",
                "沿一段文档滚屏过程，拆解遮罩区域排除、稳定窗口判定与关键实体摘要折叠。",
                "动笔前补充脱敏后的帧率/触发次数对比实测，未测前不写比例数字。",
            ),
            (
                "3. 链路解耦与闭区间选图：把好画面精准配给对应议题",
                "解释为什么必须解耦截图上传超时，以及会后如何按议题时间闭区间优先选配架构图与数据表格帧。",
                "讨论时间对齐误差与跨议题引用时的回退策略。",
            ),
        ),
        diagram_specs=(
            "图 1（流水线图）：《投屏帧降噪与闭区间配图选配流水线》——原始帧 → 字幕遮罩 → 差分与 Scroll Settle → 异步解耦上传 → 议题时间闭区间匹配代表帧。",
        ),
        related_pages=(
            "concept/multimodal-video-capture",
            "pattern/event-driven-multimodal-screen-sampling",
            "decision/adr-event-driven-screen-capture",
        ),
    ),
    TopicCandidateSpec(
        slug="k6-realtime-performance-and-contract-gates",
        title="用 Grafana k6 把接口契约与性能基线做成可重复执行的研发门禁",
        domain="testing-qa",
        article_pattern="项目展示 / 工具开发",
        evidence_keywords=("k6", "meeting-k6", "grafana k6", "performance and contract", "prometheus", "replicas", "压测"),
        aster_covered_keywords=("k6", "grafana k6", "性能压测与契约"),
        adjacent_aster_keywords=("websocket-gateway-overhaul", "voice-agent-practice-04-testing-and-evaluation"),
        alt_titles=(
            "告别一次性压测脚本：基于 k6 的接口契约与性能回归套件实践",
            "发版前怎么防止性能悄悄退化？k6 压测套件 + 多副本监控核验实录",
            "从 WebSocket 网关优化到常态化 k6 性能契约门禁",
        ),
        reader_knows="读者做过临时压测，熟悉 HTTP/WebSocket 接口与基础延迟指标（P95/P99）。",
        reader_missing="如何把一次性压测改造成兼顾契约断言、阈值门禁、多副本指标全覆盖的常态化工程资产。",
        reader_takeaway="读完能搭建轻量级 k6 契约+压测模板，并避免只看单副本监控造成的误判。",
        core_tension=(
            "每次上线前手写压测脚本很难复用，且容易只盯吞吐量忽略响应契约变形或预发环境个别副本指标缺失。"
        ),
        chapters=(
            (
                "1. 为什么常规压测脚本跑完一次就吃灰",
                "聚焦脚本复用难、缺少响应结构契约校验和多副本指标盲区三个具体问题。",
                "结合近期 k6 套件搭建与多副本 Prometheus 排查经验。",
            ),
            (
                "2. k6 套件设计：把契约校验、负载梯度与阈值门禁写在一起",
                "拆解目录组织、场景梯度、Thresholds 门禁与脱敏凭证注入方式（绝不落盘明文 Token）。",
                "动笔前补充脱敏后的 k6 阈值配置示例与一次真实基线报告结构。",
            ),
            (
                "3. 压测观测防呆：确认覆盖全部副本与测试数据清理",
                "强调多副本环境下必须核对所有活跃实例指标，并说明如何在压测后清理测试数据避免污染环境。",
                "给出适合团队日常使用的轻量执行节奏与边界。",
            ),
        ),
        diagram_specs=(
            "图 1（架构图）：《k6 契约与性能门禁执行拓扑》——脱敏配置注入 → k6 梯度施压 + 契约断言 → 全副本 Prometheus 采集核验 → 阈值门禁判定。",
        ),
        related_pages=(
            "concept/e2e-and-contract-testing",
            "concept/websocket-high-concurrency",
            "pattern/zero-secret-persistence-and-observability",
        ),
    ),
)


def _evaluate_candidates(sources: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    aster_posts = [s for s in sources if s["source_kind"] in ("aster_post", "aster_project")]
    # Exclude git_theme_7d/30d (weekly review only) and auto-command noise to prevent inflated scores
    non_aster = [
        s
        for s in sources
        if s["source_kind"] not in ("aster_post", "aster_project")
        and is_knowledge_source(s)
        and not is_auto_command_noise(s)
    ]

    ranked: List[Dict[str, Any]] = []
    for spec in TOPIC_CANDIDATES:
        ev_sources: List[Dict[str, Any]] = []
        git_commits_30d = 0
        git_commits_7d = 0
        high_sev_exp = 0
        for s in non_aster:
            sc = match_score(s, spec.evidence_keywords)
            if sc >= 4:
                ev_sources.append(s)
                meta = s.get("metadata") or {}
                if s["source_kind"] == "git_theme_cluster":
                    git_commits_30d += int(meta.get("commits_30d", 0))
                    git_commits_7d += int(meta.get("commits_7d", 0))
                if s["source_kind"] == "experience_entry" and str(meta.get("severity", "")).lower() in (
                    "critical",
                    "high",
                ):
                    high_sev_exp += 1

        direct_aster = [
            p for p in aster_posts if match_score(p, spec.aster_covered_keywords) >= 6
        ]
        adjacent_aster = [
            p
            for p in aster_posts
            if p not in direct_aster and match_score(p, spec.adjacent_aster_keywords) >= 5
        ][:4]

        if not ev_sources:
            continue

        gap_type = "空白高优选题" if not direct_aster else "深度续篇 / 补全"
        gap_bonus = 30.0 if not direct_aster else 8.0
        score = round(
            gap_bonus
            + min(len(ev_sources) * 7.0, 35.0)
            + min(git_commits_30d * 1.2, 24.0)
            + min(git_commits_7d * 2.5, 15.0)
            + min(high_sev_exp * 5.0, 20.0),
            1,
        )

        ranked.append(
            {
                "spec": spec,
                "score": score,
                "gap_type": gap_type,
                "evidence_sources": ev_sources,
                "evidence_count": len(ev_sources),
                "git_commits_30d": git_commits_30d,
                "git_commits_7d": git_commits_7d,
                "high_sev_exp": high_sev_exp,
                "direct_aster": direct_aster,
                "adjacent_aster": adjacent_aster,
            }
        )

    ranked.sort(key=lambda x: (-x["score"], -x["evidence_count"], x["spec"].slug))
    return ranked


def generate_blog_ideas(
    config: WikiConfig,
    store: WikiStore,
    mode: str = "local",
    top_outlines: int = 3,
    reference_date: Optional[date] = None,
    sanitizer: Optional[Sanitizer] = None,
    llm_client: Optional[OptionalLLMClient] = None,
) -> Dict[str, Any]:
    """Generate prioritized blog topic pool + top practical-tech-writing outlines (human-safe)."""
    started_at = utc_now_iso()
    today_iso = (reference_date or date.today()).isoformat()
    san = sanitizer or Sanitizer.from_config(config.sanitizer_cfg)
    llm = llm_client or OptionalLLMClient(
        timeout_seconds=int(config.llm_cfg.get("timeout_seconds", 45)),
        sanitizer=san,
        store=store,
    )
    if llm.store is None:
        llm.store = store

    mode_info = llm.resolve_mode(mode)
    requested_mode = mode_info["requested_mode"] or "local"
    effective_mode = mode_info["effective_mode"] or "local"
    fallback_reason = mode_info["fallback_reason"]
    use_llm = effective_mode == "llm"

    sources = store.list_sources()
    aster_posts = [s for s in sources if s["source_kind"] in ("aster_post", "aster_project")]
    ranked = _evaluate_candidates(sources)

    drafts_dir = config.vault_dir / "drafts"
    drafts_dir.mkdir(parents=True, exist_ok=True)

    # Pre-scan existing drafts on disk (NEVER unlink before rendering completes!)
    existing_drafts: Dict[str, Dict[str, Any]] = {}
    for md_file in sorted(drafts_dir.glob("*.md")):
        info = inspect_existing_vault_file(md_file)
        if info:
            rel = str(md_file.relative_to(config.vault_dir))
            info["rel_path"] = rel
            existing_drafts[rel] = info

    valid_page_ids = {p["page_id"] for p in store.list_wiki_pages()}

    all_draft_pages: List[Dict[str, Any]] = []
    all_draft_links: List[Dict[str, Any]] = []
    files_to_write: List[Tuple[Path, str]] = []
    touched_rels: Set[str] = set()

    # 1. Prepare `vault/drafts/blog-topic-pool.md`
    pool_page_id = "draft/blog-topic-pool"
    pool_rel = "drafts/blog-topic-pool.md"
    touched_rels.add(pool_rel)
    pool_provenance: List[Dict[str, str]] = []
    seen_prov: Set[str] = set()
    for item in ranked[:6]:
        for src in item["evidence_sources"]:
            if src["source_id"] not in seen_prov:
                seen_prov.add(src["source_id"])
                pool_provenance.append(
                    {
                        "source_id": src["source_id"],
                        "title": src["title"],
                        "date": (src.get("published_at") or today_iso)[:10],
                        "kind": src["source_kind"],
                    }
                )
                break

    pool_links: List[str] = []
    pool_out_links: List[Dict[str, Any]] = []
    for idx, item in enumerate(ranked[:top_outlines], 1):
        oid = f"draft/outline-{idx:02d}-{item['spec'].slug}"
        pool_links.append(f"[[{oid}|{item['spec'].title}]]")
        pool_out_links.append(
            {"source_page_id": pool_page_id, "target_page_id": oid, "relation": "proposes", "weight": 2.0}
        )

    pool_file = config.vault_dir / pool_rel
    if pool_rel in existing_drafts and existing_drafts[pool_rel]["is_protected"]:
        rec, out_lks = build_page_record_from_disk(
            existing_drafts[pool_rel], config.vault_dir, "draft", today_iso
        )
        all_draft_pages.append(rec)
        all_draft_links.extend(out_lks)
    else:
        pool_lines = [
            "# 个人博客高复利选题池（空白主题分析）",
            "",
            f"> **分析基准**：已比对 **{len(aster_posts)} 篇** Aster 已发布文章/项目与近期工程提交主题、经验包及 Inbox 笔记；写作骨架全面对齐 `practical-tech-writing`（问题驱动、直接陈述、重事实与边界、无实测不编数据）。",
            "",
            "## 优先级选题矩阵",
            "",
            "| 排名 | 机会分 | 空白类型 | 推荐选题 | 领域 | 支撑证据 | 已有相邻文章 |",
            "|---|---|---|---|---|---|---|",
        ]
        for idx, item in enumerate(ranked, 1):
            sp: TopicCandidateSpec = item["spec"]
            adj_titles: List[str] = []
            for p in item["adjacent_aster"]:
                t = p["title"]
                if t not in adj_titles:
                    adj_titles.append(t)
                if len(adj_titles) >= 2:
                    break
            adj_str = "；".join(adj_titles) if adj_titles else "无直接重叠"
            ev_str = f"{item['evidence_count']} 源"
            if item["git_commits_30d"]:
                ev_str += f" / {item['git_commits_30d']} commits"
            if item["high_sev_exp"]:
                ev_str += f" / {item['high_sev_exp']} 高危坑"
            pool_lines.append(
                f"| #{idx} | **{item['score']}** | `{item['gap_type']}` | {sp.title} | `{DOMAIN_LABELS.get(sp.domain, sp.domain)}` | {ev_str} | {adj_str} |"
            )

        pool_lines.extend(["", "## 已自动生成的深度写作大纲（可直接开写）", ""])
        for idx, item in enumerate(ranked[:top_outlines], 1):
            sp = item["spec"]
            oid = f"draft/outline-{idx:02d}-{sp.slug}"
            pool_lines.append(
                f"{idx}. [[{oid}|{sp.title}]]（`{item['gap_type']}` · 机会分 **{item['score']}** · 文章类型：`{sp.article_pattern}`）"
            )

        pool_auto = san.sanitize_text("\n".join(pool_lines)).text
        pool_meta = {
            "okf_version": "0.2",
            "type": "Draft",
            "id": pool_page_id,
            "slug": "blog-topic-pool",
            "title": "个人博客高复利选题池（空白主题分析）",
            "description": f"交叉比对近 30 天高频工程主题、脱敏经验包与已发布的 {len(aster_posts)} 篇 Aster 文章，识别高含金量未写主题。",
            "domain": "knowledge-architecture",
            "tags": ["博客选题", "practical-tech-writing", "知识空白"],
            "status": "active",
            "confidence": "high",
            "sources_count": len(pool_provenance),
            "updated_at": today_iso,
            "last_verified": today_iso,
            "provenance": pool_provenance,
            "links": pool_links,
        }
        existing_pool_raw = existing_drafts[pool_rel]["raw"] if pool_rel in existing_drafts else None
        pool_body, pool_managed = compose_partitioned_document(
            pool_meta, pool_auto, existing_markdown=existing_pool_raw
        )
        files_to_write.append((pool_file, pool_body))
        all_draft_pages.append(
            {
                "page_id": pool_page_id,
                "page_type": "draft",
                "slug": "blog-topic-pool",
                "title": "个人博客高复利选题池（空白主题分析）",
                "description": f"基于 {len(aster_posts)} 篇已发文章与近期高频工程主题交叉比对产出的优先级选题池。",
                "domain": "knowledge-architecture",
                "tags": ["博客选题", "practical-tech-writing", "知识空白"],
                "status": "active",
                "confidence": "high",
                "managed_by": pool_managed,
                "locked": False,
                "file_path": pool_rel,
                "body_markdown": pool_body,
                "provenance": pool_provenance,
                "links": pool_links,
                "sources_count": len(pool_provenance),
                "updated_at": today_iso,
                "last_verified": today_iso,
            }
        )
        all_draft_links.extend(pool_out_links)

    # 2. Prepare Top-N deep outlines in memory
    outline_outputs: List[Dict[str, Any]] = []
    for idx, item in enumerate(ranked[:top_outlines], 1):
        sp = item["spec"]
        outline_slug = f"outline-{idx:02d}-{sp.slug}"
        outline_page_id = f"draft/{outline_slug}"
        outline_rel = f"drafts/{outline_slug}.md"
        out_path = config.vault_dir / outline_rel
        touched_rels.add(outline_rel)

        if outline_rel in existing_drafts and existing_drafts[outline_rel]["is_protected"]:
            rec, out_lks = build_page_record_from_disk(
                existing_drafts[outline_rel], config.vault_dir, "draft", today_iso
            )
            all_draft_pages.append(rec)
            all_draft_links.extend(out_lks)
            outline_outputs.append(
                {
                    "rank": idx,
                    "page_id": rec["page_id"],
                    "slug": sp.slug,
                    "title": rec["title"],
                    "score": item["score"],
                    "gap_type": item["gap_type"],
                    "file_path": str(out_path),
                    "preserved_human": True,
                }
            )
            continue

        provenance = [
            {
                "source_id": s["source_id"],
                "title": s["title"],
                "date": (s.get("published_at") or s.get("updated_at") or today_iso)[:10],
                "kind": s["source_kind"],
            }
            for s in item["evidence_sources"][:8]
        ]

        out_links: List[Dict[str, Any]] = [
            {"source_page_id": outline_page_id, "target_page_id": pool_page_id, "relation": "part_of", "weight": 1.5}
        ]
        link_strings: List[str] = [f"[[{pool_page_id}|个人博客高复利选题池]]"]
        for rp in sp.related_pages:
            if rp in valid_page_ids:
                link_strings.append(f"[[{rp}]]")
                out_links.append(
                    {"source_page_id": outline_page_id, "target_page_id": rp, "relation": "draws_from", "weight": 2.0}
                )

        llm_angle_note = ""
        if use_llm:
            ev_titles = "\n".join(f"- {s['title']}" for s in item["evidence_sources"][:6])
            llm_angle_note = (
                llm.complete(
                    system_prompt=(
                        "你是中文实用主义技术写作编辑（参考 practical-tech-writing 风格：直接陈述、问题驱动、不反问、不编造数据）。"
                        "请给这篇大纲补充一段 120 字以内的开篇切入建议与需要特别注意的边界提醒。"
                    ),
                    user_prompt=f"选题：{sp.title}\n核心矛盾：{sp.core_tension}\n真实素材：\n{ev_titles}",
                    max_tokens=300,
                )
                or ""
            )

        lines = [
            f"# 写作大纲 #{idx}：{sp.title}",
            "",
            f"> **选题定位**：`{item['gap_type']}` ｜ **机会分**：`{item['score']}` ｜ **推荐结构**：`{sp.article_pattern}` ｜ **文风基线**：`practical-tech-writing`（问题驱动 · 直接陈述 · 证据与边界先行）",
            "",
            "## 标题备选",
            "",
        ]
        for ti, alt in enumerate(sp.alt_titles, 1):
            lines.append(f"{ti}. {alt}")

        lines.extend(
            [
                "",
                "## 读者阅读路径（动笔工作笔记）",
                "",
                f"- **读者已知**：{sp.reader_knows}",
                f"- **当前缺少的理解**：{sp.reader_missing}",
                f"- **读完能作出的判断**：{sp.reader_takeaway}",
                "",
                "## 核心矛盾与写作边界",
                "",
                sp.core_tension,
                "",
            ]
        )
        if llm_angle_note:
            lines.extend(["### 编辑切入提示（LLM 增强）", "", llm_angle_note.strip(), ""])

        if item["adjacent_aster"]:
            lines.extend(["### 与已发布 Aster 文章的分工（防重复）", ""])
            for ap in item["adjacent_aster"]:
                lines.append(
                    f"- 已发布：`{ap['published_at']}` 《{ap['title']}》——本篇只衔接结论，不重复基础铺垫。"
                )
            lines.append("")

        lines.extend(["## 分章节论证骨架", ""])
        for ch_title, ch_mech, ch_ev in sp.chapters:
            lines.extend(
                [
                    f"### {ch_title}",
                    "",
                    f"- **核心推进**：{ch_mech}",
                    f"- **素材与真实性核查**：{ch_ev}",
                    "",
                ]
            )

        lines.extend(["## 可复用配图与架构图规划", ""])
        for dg in sp.diagram_specs:
            lines.append(f"- {dg}")
        lines.append("")

        lines.extend(
            [
                "## 动笔前真实性与去 AI 味自查（practical-tech-writing）",
                "",
                "- [ ] 正文保持直接陈述，不用连续设问或反问串联技术说明",
                "- [ ] 所有脱敏案例用通用工程对象还原，不带入内网地址、私有表名或敏感凭证",
                "- [ ] 凡涉及耗时、拦截率或资源对比，必须先补齐可复现口径再写具体数字",
                "- [ ] 明确标注已有实现、局部验证与待补实验之间的边界",
                "",
                "## 关联 Wiki 知识卡片",
                "",
            ]
        )
        for lk in link_strings:
            lines.append(f"- {lk}")

        lines.extend(
            [
                "",
                "## 脱敏素材溯源 (Provenance)",
                "",
                "| 来源 ID | 标题 | 类型 | 日期 |",
                "|---|---|---|---|",
            ]
        )
        for p in provenance:
            lines.append(f"| `{p['source_id']}` | {p['title']} | `{p['kind']}` | `{p['date']}` |")

        outline_auto = san.sanitize_text("\n".join(lines)).text
        outline_meta = {
            "okf_version": "0.2",
            "type": "Draft",
            "id": outline_page_id,
            "slug": outline_slug,
            "title": f"写作大纲 #{idx}：{sp.title}",
            "description": sp.core_tension[:160],
            "domain": sp.domain,
            "tags": ["博客大纲", "practical-tech-writing", sp.domain, item["gap_type"]],
            "status": "draft",
            "confidence": "high",
            "sources_count": len(provenance),
            "updated_at": today_iso,
            "last_verified": today_iso,
            "provenance": provenance,
            "links": link_strings,
        }
        existing_raw = existing_drafts[outline_rel]["raw"] if outline_rel in existing_drafts else None
        outline_body, outline_managed = compose_partitioned_document(
            outline_meta, outline_auto, existing_markdown=existing_raw
        )
        files_to_write.append((out_path, outline_body))

        all_draft_pages.append(
            {
                "page_id": outline_page_id,
                "page_type": "draft",
                "slug": outline_slug,
                "title": f"写作大纲 #{idx}：{sp.title}",
                "description": sp.core_tension[:160],
                "domain": sp.domain,
                "tags": ["博客大纲", "practical-tech-writing", sp.domain],
                "status": "draft",
                "confidence": "high",
                "managed_by": outline_managed,
                "locked": False,
                "file_path": outline_rel,
                "body_markdown": outline_body,
                "provenance": provenance,
                "links": link_strings,
                "sources_count": len(provenance),
                "updated_at": today_iso,
                "last_verified": today_iso,
            }
        )
        all_draft_links.extend(out_links)
        outline_outputs.append(
            {
                "rank": idx,
                "page_id": outline_page_id,
                "slug": sp.slug,
                "title": sp.title,
                "score": item["score"],
                "gap_type": item["gap_type"],
                "file_path": str(out_path),
            }
        )

    # 3. Preserve any existing hand-written / hybrid drafts NOT regenerated this run
    prunable_drafts: List[Path] = []
    preserved_drafts_count = 0
    for rel, info in existing_drafts.items():
        if rel in touched_rels:
            continue
        if info["is_protected"] or info["human_notes"] or info["managed_by"] in ("human", "hybrid"):
            rec, out_lks = build_page_record_from_disk(info, config.vault_dir, "draft", today_iso)
            all_draft_pages.append(rec)
            all_draft_links.extend(out_lks)
            preserved_drafts_count += 1
        elif info["can_auto_prune"]:
            prunable_drafts.append(info["path"])

    # 4. Atomically write all new/updated draft files first
    for target_path, content in files_to_write:
        atomic_write_text(target_path, content)

    # 5. ONLY AFTER atomic writes succeed, prune stale confirmed auto-generated drafts
    for stale_md in prunable_drafts:
        try:
            if stale_md.exists():
                stale_md.unlink()
        except OSError:
            pass

    # 6. Atomically replace `draft` pages in SQLite (eliminates ghost drafts, keeps human drafts!)
    store.replace_wiki_pages_by_types(("draft",), all_draft_pages, all_draft_links)

    if use_llm and llm.last_error and llm.api_calls > 0:
        fallback_reason = f"llm_partial_error({llm.last_error})"

    run_details = {
        "requested_mode": requested_mode,
        "effective_mode": effective_mode,
        "fallback_reason": fallback_reason,
        "llm_cache_hits": llm.cache_hits,
        "llm_api_calls": llm.api_calls,
        "aster_posts_analyzed": len(aster_posts),
        "candidates_ranked": len(ranked),
        "outlines_generated": len(outline_outputs),
        "preserved_human_drafts": preserved_drafts_count,
        "pool_path": str(pool_file),
    }
    store.record_run(
        action="blog-ideas",
        mode=effective_mode,
        ingested_count=len(all_draft_pages),
        details=run_details,
        started_at=started_at,
    )
    store.add_audit_log(
        event_type="blog-ideas",
        summary=(
            f"Generated blog topic pool ({len(ranked)} candidates, {len(outline_outputs)} outlines, "
            f"preserved_human={preserved_drafts_count}, mode={effective_mode})."
        ),
        payload=run_details,
    )

    return {
        "pool_page_id": pool_page_id,
        "pool_file": str(pool_file),
        "aster_posts_analyzed": len(aster_posts),
        "candidates_count": len(ranked),
        "outlines": outline_outputs,
        "preserved_human_drafts": preserved_drafts_count,
        "requested_mode": requested_mode,
        "effective_mode": effective_mode,
        "fallback_reason": fallback_reason,
    }
