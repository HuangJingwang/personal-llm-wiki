"""Bilingual engineering ontology, dynamic candidate discovery, & structural extractors.

Every Concept, Pattern, and Personal ADR definition acts as a semantic anchor
for deterministic local distillation; cards are ONLY emitted when grounded by
real ingested sources, and recurring uncovered topics are dynamically promoted
to `status: draft` candidate Concept cards.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple


DOMAIN_LABELS: Dict[str, str] = {
    "ai-agent": "AI Agent 与多模态系统",
    "knowledge-architecture": "知识架构与 OKF / RAG",
    "backend-distributed": "高并发后端与分布式基础",
    "testing-qa": "自动化测试、Evals 与质量门禁",
    "frontend-ui": "前端交互与浮层治理",
    "security-auth": "权限模型与安全防线",
    "general-engineering": "通用工程实践",
}


@dataclass(frozen=True)
class ConceptSpec:
    slug: str
    title: str
    domain: str
    description: str
    keywords: Tuple[str, ...]
    tags: Tuple[str, ...] = ()
    related_concepts: Tuple[str, ...] = ()
    is_dynamic: bool = False


@dataclass(frozen=True)
class PatternSpec:
    slug: str
    title: str
    domain: str
    pattern_kind: str  # "engineering-pattern" | "anti-pattern"
    severity: str  # "critical" | "high" | "medium"
    description: str
    keywords: Tuple[str, ...]
    scenario: str
    root_cause: str
    solution_points: Tuple[str, ...]
    tradeoffs: Tuple[str, ...]
    checklist_items: Tuple[str, ...]
    related_concepts: Tuple[str, ...] = ()


@dataclass(frozen=True)
class DecisionSpec:
    slug: str
    title: str
    domain: str
    description: str
    keywords: Tuple[str, ...]
    context: str
    decision: str
    alternatives_rejected: Tuple[str, ...]
    tradeoffs: Tuple[str, ...]
    revisit_when: Tuple[str, ...]
    related_concepts: Tuple[str, ...] = ()
    related_patterns: Tuple[str, ...] = ()


CONCEPT_SPECS: Tuple[ConceptSpec, ...] = (
    ConceptSpec(
        slug="voice-agent",
        title="Voice Agent 与实时语音架构",
        domain="ai-agent",
        description="面向会议与实时对话的语音 Agent 架构，涵盖模型接入路线、端到端与级联链路、唤醒打断、前后台分离和模型评测。",
        keywords=("voice agent", "voice ai", "mina", "实时语音", "语音模型", "语音链路", "语音助手", "qwen"),
        tags=("Voice Agent", "Voice AI", "实时语音", "Mina"),
        related_concepts=("pipecat-and-realtime-pipeline", "llm-evaluation-and-replayer", "multimodal-video-capture", "foreground-background-memory"),
    ),
    ConceptSpec(
        slug="pipecat-and-realtime-pipeline",
        title="Pipecat、LiveKit 与实时音视频 Pipeline",
        domain="ai-agent",
        description="基于 Pipecat、LiveKit 与 LiteLLM 的帧级流式音视频管道编排、VAD/轮次检测、可观测性埋点与多路输入控制。",
        keywords=("pipecat", "livekit", "litellm", "实时语音链路", "唤醒", "播报埋点", "rtc"),
        tags=("Pipecat", "LiveKit", "LiteLLM", "RTC"),
        related_concepts=("voice-agent", "multimodal-video-capture", "foreground-background-memory"),
    ),
    ConceptSpec(
        slug="rag-and-okf-wiki",
        title="从 RAG 到 OKF 0.2 与编译型 LLM Wiki",
        domain="knowledge-architecture",
        description="系统比较传统 RAG、GraphRAG、LightRAG、PageIndex、时序图谱与编译型 LLM Wiki，并以 OKF 0.2 统一元数据、来源溯源与信任信号。",
        keywords=("okf", "llm wiki", "graphrag", "lightrag", "pageindex", "graphiti", "rag", "知识图谱", "知识库"),
        tags=("OKF", "LLM Wiki", "RAG", "GraphRAG", "LightRAG", "知识图谱"),
        related_concepts=("llm-structured-output-grounding", "foreground-background-memory", "elasticsearch-and-search"),
    ),
    ConceptSpec(
        slug="multimodal-video-capture",
        title="多模态共享屏幕视频采集与视觉理解",
        domain="ai-agent",
        description="面向 AI 会议助手的共享屏幕采集策略：告别死板定时截图，结合帧变化检测、滚动稳定检测（scroll settle）、字幕遮罩与关键帧配图选配。",
        keywords=("视频采集", "共享屏幕", "video-collector", "visualframe", "vision", "scroll settle", "投屏视觉", "多模态", "subtitle", "ffmpeg"),
        tags=("多模态", "视频采集", "共享屏幕", "RTC", "Vision"),
        related_concepts=("voice-agent", "pipecat-and-realtime-pipeline", "llm-structured-output-grounding"),
    ),
    ConceptSpec(
        slug="llm-structured-output-grounding",
        title="LLM 结构化输出容错与确定性 Grounding",
        domain="ai-agent",
        description="大模型结构化输出在生产环境的稳定性治理：strict json_schema 降级回退、截断拆分、条目级裁剪、移除脆弱后置正则裁判并建立可溯源 Grounding。",
        keywords=("json_schema", "invalid_json", "grounding", "结构化输出", "自愈重试", "未转义引号", "mapreduce", "优雅裁剪", "未决判定", "strict-schema"),
        tags=("LLM", "结构化输出", "Grounding", "容错设计"),
        related_concepts=("llm-evaluation-and-replayer", "rag-and-okf-wiki", "multimodal-video-capture"),
    ),
    ConceptSpec(
        slug="llm-evaluation-and-replayer",
        title="LLM & Voice Agent 自动化评测体系",
        domain="testing-qa",
        description="让 AI 当测试用户并构建包含数据集（Datasets）、确定性评分器（Graders）、裁判模型（Judges）与虚拟回放器（Virtual Replayer）的闭环评测。",
        keywords=("evals", "evaluation", "grader", "judge", "replayer", "测试用户", "模型评测", "voice-model-comparison", "自动化测试"),
        tags=("AI 评测", "Evals", "Virtual Replayer", "自动化测试"),
        related_concepts=("voice-agent", "llm-structured-output-grounding", "e2e-and-contract-testing"),
    ),
    ConceptSpec(
        slug="foreground-background-memory",
        title="前后台分离与 Agent 长期记忆管理",
        domain="ai-agent",
        description="将低延迟交互主链路与后台异步记忆整理、工具写操作、长期上下文沉淀解耦，兼顾实时体验与记忆一致性。",
        keywords=("前后台分离", "记忆管理", "长期记忆", "qq-fish", "background-memory", "write-once", "companion"),
        tags=("前后台分离", "记忆管理", "长期记忆", "Agent"),
        related_concepts=("voice-agent", "rag-and-okf-wiki", "websocket-high-concurrency"),
    ),
    ConceptSpec(
        slug="websocket-high-concurrency",
        title="WebSocket 高并发网关与消息可靠投递",
        domain="backend-distributed",
        description="大规模 WebSocket 实时网关的全链路性能优化、多节点路由治理、topicVersion 断线补偿/补发机制与无线程阻塞队列设计。",
        keywords=("websocket", "实时网关", "消息丢失", "topicversion", "resync", "threadless", "多节点治理"),
        tags=("WebSocket", "高并发", "实时网关", "性能优化"),
        related_concepts=("pulsar-and-event-streaming", "jvm-concurrency-and-zgc", "e2e-and-contract-testing"),
    ),
    ConceptSpec(
        slug="pulsar-and-event-streaming",
        title="Apache Pulsar、BookKeeper 与高性能消息队列",
        domain="backend-distributed",
        description="存算分离消息中间件架构解析，涵盖 Pulsar 定时消息、BookKeeper 存储引擎、Disruptor 内存环形队列与 EventBus 解耦模式。",
        keywords=("pulsar", "bookkeeper", "disruptor", "eventbus", "消息队列", "定时发送", "内存队列"),
        tags=("Pulsar", "BookKeeper", "Disruptor", "消息队列"),
        related_concepts=("websocket-high-concurrency", "jvm-concurrency-and-zgc", "database-tx-and-consistency"),
    ),
    ConceptSpec(
        slug="openfga-and-rebac-auth",
        title="ReBAC 关系权限模型与 OpenFGA 实战",
        domain="security-auth",
        description="细粒度关系型权限系统设计：ReBAC 与 OPA 选型对比、OpenFGA 模块化建模、图遍历、Search With Permissions 性能权衡与部署实践。",
        keywords=("openfga", "rebac", "opa", "权限系统", "权限模型", "search with permissions"),
        tags=("OpenFGA", "ReBAC", "权限系统", "安全"),
        related_concepts=("database-tx-and-consistency", "security-and-sanitization"),
    ),
    ConceptSpec(
        slug="jvm-concurrency-and-zgc",
        title="Modern Java (JDK 21)、虚拟线程与分代 ZGC",
        domain="backend-distributed",
        description="从 JDK 8 升级到 JDK 21 的语言特性、虚拟线程调度模型、ZGC/分代 ZGC 低延迟垃圾回收，以及 Redisson 分布式锁并发控制。",
        keywords=("jdk21", "jdk8", "虚拟线程", "zgc", "redisson", "分布式锁", "jvm", "java21", "temporal"),
        tags=("Java", "JDK21", "虚拟线程", "ZGC", "并发"),
        related_concepts=("websocket-high-concurrency", "pulsar-and-event-streaming", "database-tx-and-consistency"),
    ),
    ConceptSpec(
        slug="database-tx-and-consistency",
        title="数据库事务、存储引擎与跨视图一致性",
        domain="backend-distributed",
        description="涵盖 MongoDB/MySQL 事务机制对比、jOOQ 事务内读写绑定防死锁、ES 延迟绕开策略与写后多视图投影核验。",
        keywords=("mongodb", "mysql", "jooq", "事务", "deadlock", "死锁", "projection", "投影", "数据一致", "lexorank"),
        tags=("数据库", "事务", "一致性", "MongoDB", "jOOQ"),
        related_concepts=("elasticsearch-and-search", "openfga-and-rebac-auth", "e2e-and-contract-testing"),
    ),
    ConceptSpec(
        slug="elasticsearch-and-search",
        title="Elasticsearch 倒排索引与检索一致性",
        domain="backend-distributed",
        description="倒排索引核心结构与近实时写入延迟特征，以及业务写链路和自动化测试中应对 ES 检索未命中的正确姿势。",
        keywords=("elasticsearch", "倒排索引", "es 延迟", "usees", "es 关键词检索", "es"),
        tags=("Elasticsearch", "倒排索引", "搜索"),
        related_concepts=("database-tx-and-consistency", "rag-and-okf-wiki"),
    ),
    ConceptSpec(
        slug="e2e-and-contract-testing",
        title="桌面/Web E2E、契约测试与 k6 性能门禁",
        domain="testing-qa",
        description="拒绝虚假通过的高保真测试工程：Anti-Bypass 防绕过原则、UI 端到端闭环、k6 性能契约套件、测试数据保留契约与 Agentic 自愈沉淀。",
        keywords=("anti-bypass", "keep-test-data", "webdriver", "k6", "契约单测", "round-trip", "自愈沉淀", "includedproperties", "webhook", "prometheus"),
        tags=("E2E", "k6", "契约测试", "Anti-Bypass", "自愈"),
        related_concepts=("ui-overlay-and-layout", "llm-evaluation-and-replayer", "database-tx-and-consistency"),
    ),
    ConceptSpec(
        slug="ui-overlay-and-layout",
        title="前端浮层生命周期、作用域隔离与防遮挡治理",
        domain="frontend-ui",
        description="复杂工作台 UI 的高频顽疾治理：高层弹窗内二级弹层 z-index 与 elementFromPoint 校验、右键菜单孤儿浮层隔离、容器防裁切与作用域限定选择器。",
        keywords=("overlay", "z-index", "elementfrompoint", "nz-submenu", "浮层", "右键菜单", "下拉", "遮挡", "裁切", "selector-scope"),
        tags=("UI", "Overlay", "z-index", "前端治理"),
        related_concepts=("e2e-and-contract-testing",),
    ),
    ConceptSpec(
        slug="security-and-sanitization",
        title="研发安全边界与敏感信息脱敏治理",
        domain="security-auth",
        description="录制试调禁止落盘明文 Token/Cookie、Webhook 真实签发与轮换验证，以及个人知识库脱离企业内网的强脱敏红线。",
        keywords=("token", "cookie", "脱敏治理", "敏感信息脱敏", "webhook", "secret", "明文", "轮换", "安全防线"),
        tags=("安全", "脱敏", "Webhook", "隐私边界"),
        related_concepts=("openfga-and-rebac-auth", "e2e-and-contract-testing", "rag-and-okf-wiki"),
    ),
)


PATTERN_SPECS: Tuple[PatternSpec, ...] = (
    PatternSpec(
        slug="foreground-background-separation",
        title="前后台分离与异步记忆编排模式",
        domain="ai-agent",
        pattern_kind="engineering-pattern",
        severity="high",
        description="将实时交互主回路（语音/对话响应）与耗时的后台推理、记忆摘要、外部工具写入彻底解耦。",
        keywords=("前后台分离", "background-memory", "记忆管理", "mina-agent", "实时语音"),
        scenario="实时 Voice Agent 或会议助手需要在亚秒级响应用户说话，同时又要完成文档检索、任务更新和长上下文记忆整理。",
        root_cause="若把记忆摘要、跨文档检索与同步工具调用直接塞进主对话链路，首字延迟（TTFT）剧烈抖动，用户打断时极易造成状态撕裂。",
        solution_points=(
            "前台通道只保留低延迟感知、流式回复与即时状态反馈；",
            "后台 worker 通过事件队列异步执行记忆提炼、结构化成果整理与慢速工具调用；",
            "通过显式版本号或会话状态机同步前后台视图，避免旧结论覆盖新决策。",
        ),
        tradeoffs=(
            "增加事件状态同步和最终一致性处理复杂度；",
            "需要明确哪些事实允许延迟生效，哪些必须实时查业务接口。",
        ),
        checklist_items=(
            "确认实时响应链路未同步阻塞在慢速 LLM 总结或外部写接口上",
            "后台异步写回状态时携带会话/版本号，防止陈旧任务覆盖最新上下文",
        ),
        related_concepts=("voice-agent", "foreground-background-memory", "pipecat-and-realtime-pipeline"),
    ),
    PatternSpec(
        slug="write-once-idempotent-tool-retry",
        title="Agent 工具调用超时与 Write-Once 幂等重试模式",
        domain="ai-agent",
        pattern_kind="engineering-pattern",
        severity="critical",
        description="工具调用超时但不确定下游是否成功时，借助幂等键与状态回查避免 LLM 重试触发重复写入。",
        keywords=("write-once", "重复写入", "超时", "重试", "idempotency", "optimistic-lock", "幂等"),
        scenario="LLM 触发创建任务、更新记录或发送外部通知的写工具时遭遇网络超时或网关 504，模型自动再次发起工具调用。",
        root_cause="调用方超时不等于服务端未执行；缺少请求级幂等键和结果回读机制时，LLM 的重试会制造脏数据和重复副作用。",
        solution_points=(
            "为所有带副作用的工具分配确定性业务幂等键（Idempotency Key / Request Token）；",
            "超时恢复前优先查询业务状态或利用服务端唯一约束做 Write-Once 保护；",
            "并发修改场景叠加乐观锁版本校验，向模型返回可理解的冲突提示而非静默覆盖。",
        ),
        tradeoffs=(
            "需要服务端与工具封装层共同维护幂等表或状态字段；",
            "重试策略需区分只读查询与写操作，避免一刀切自动重试。",
        ),
        checklist_items=(
            "所有写类 Agent Tool 是否具备幂等键或唯一约束防止重试重复写入",
            "超时后是否先回查状态/返回明确不确定语义，而不是盲目重放写请求",
        ),
        related_concepts=("voice-agent", "foreground-background-memory", "database-tx-and-consistency"),
    ),
    PatternSpec(
        slug="llm-structured-output-resilience",
        title="LLM 结构化输出容错、条目级降级与确定性 Grounding",
        domain="ai-agent",
        pattern_kind="engineering-pattern",
        severity="high",
        description="用协议降级、定向 JSON 修复、条目级优雅裁剪与可溯源 Grounding，替代脆弱的后置正则语义硬拦截。",
        keywords=("json_schema", "invalid_json", "grounding", "自愈重试", "优雅裁剪", "未转义引号", "正则", "截断", "outcomes"),
        scenario="复杂会议理解、阶段纪要与会后成果输出需要稳定 JSON 结构，但不同模型网关对 strict json_schema 支持不一，常出现 200 invalid_json 或超长截断。",
        root_cause="过度依赖单一模型严格模式，或试图在输出后叠加大量正则规则充当语义裁判，既容易被特殊引号/截断击穿，又会误杀合法口语表达。",
        solution_points=(
            "检测到 200 invalid_json 时自动降级 schema 约束并触发单次带错误上下文的自愈重试；",
            "针对未转义引号、Markdown 反斜杠与超长截断提供确定性修复和分段处理；",
            "单条内容出现证据瑕疵时执行条目级优雅裁剪 + 软告警，保留其余高价值条目；",
            "移除脆性后置正则语义裁判，改为显式来源 ID（如 visualFrameIds/原话引用）配合离线 Evals 回归。",
        ),
        tradeoffs=(
            "单次自愈重试会小幅增加尾部延迟和 Token 成本，必须严格限制重试上限为 1 次；",
            "放松硬拦截后需要完善的离线评测集兜底质量回归。",
        ),
        checklist_items=(
            "模型结构化输出是否兼容 HTTP 200 invalid_json 降级与单次纠偏重试",
            "是否存在把整份成果直接丢弃的过严校验，是否已改为条目级优雅裁剪",
            "是否避免使用脆弱正则做语义裁判，改用确定性引用 Grounding 与 Evals 验证",
        ),
        related_concepts=("llm-structured-output-grounding", "llm-evaluation-and-replayer"),
    ),
    PatternSpec(
        slug="transaction-es-consistency-and-projection",
        title="事务内禁用 ES 读后写与跨视图投影一致校验",
        domain="backend-distributed",
        pattern_kind="anti-pattern",
        severity="critical",
        description="同一事务内先查后改必须绑定同一数据库事务上下文并禁用 ES 近实时查询，且写操作后须核对列表/计数投影一致性。",
        keywords=("jooq", "deadlock", "usees", "projection", "跨视图", "死锁", "es 延迟", "重复默认视图", "事务"),
        scenario="后端在事务内先按条件查询已有记录再决定插入/更新默认视图或任务，或写库后前端立即读取列表视图与侧栏聚合统计。",
        root_cause="事务内走 ES 查询会因索引刷新延迟漏查刚写入的数据，进而重复创建或触发唯一键冲突；另开数据库连接查询则会与当前未提交事务产生锁等待甚至自死锁。",
        solution_points=(
            "事务内先查后改同一张表时，强制复用当前事务 DSL/Connection，并显式关闭 ES 查询（直连主库当前事务）；",
            "写操作完成后不仅断言接口返回 200，还要跨列表投影、详情视图与侧栏聚合计数交叉核验；",
            "开关类参数（如 includedProperties）必须同时验证正向写入与反向排除，防止默认全拷贝污染。",
        ),
        tradeoffs=(
            "事务内直连主库会增加主库短时读压，应控制事务粒度并保持索引精准；",
            "多视图跨读校验会增加集成测试耗时，但能提前拦截高危数据静默漂移。",
        ),
        checklist_items=(
            "事务内先查后改同表是否复用同一事务连接并禁用 ES 近实时查询",
            "写接口变更后是否验证列表投影、详情回读与侧栏聚合计数三处一致",
            "可选属性/开关矩阵是否包含反向排除（Negative Exclusion）断言",
        ),
        related_concepts=("database-tx-and-consistency", "elasticsearch-and-search", "e2e-and-contract-testing"),
    ),
    PatternSpec(
        slug="ui-overlay-isolation-and-anti-occlusion",
        title="浮层作用域隔离、防遮挡与孤儿菜单治理模式",
        domain="frontend-ui",
        pattern_kind="anti-pattern",
        severity="critical",
        description="针对复杂工作台弹窗、右键菜单与二级弹层，强制做作用域隔离、z-index 层级验证和 elementFromPoint 防遮挡断言。",
        keywords=("overlay", "z-index", "elementfrompoint", "nz-submenu", "孤儿浮层", "浮层", "作用域", "右键菜单", "遮挡", "裁切"),
        scenario="设置弹窗等高层容器中再弹出二级确认框，或侧边栏树节点连续右键切换带子菜单的上下文菜单。",
        root_cause="共享下拉菜单实例或全局信号状态在跨节点切换时串扰，导致子菜单定位漂移到 (0,0) 成为孤儿浮层；固定层级 z-index 不当则导致二级弹层被父弹窗遮挡无法点击。",
        solution_points=(
            "跨节点右键菜单改用受控服务实例化，将子菜单展开状态按菜单作用域严格隔离；",
            "测试定位器必须限定在当前激活浮层容器内，禁止全局模糊匹配命中底层同名组件；",
            "对高层弹窗内二级弹层强制执行 `elementFromPoint` 命中校验，验证用户真实可点；",
            "选中下拉或点击右键项打开新弹窗后，断言旧浮层自动收起且无文字重叠或容器裁切。",
        ),
        tradeoffs=(
            "按作用域管理弹层实例需要显式清理生命周期，防止内存泄漏；",
            "视觉与坐标断言对窗口尺寸敏感，应在固定视口下配合截图巡检。",
        ),
        checklist_items=(
            "高层弹窗内弹出二级浮层时是否校验 z-index 与 elementFromPoint 真实可点",
            "多行/多节点右键子菜单是否按菜单作用域隔离状态，防止 (0,0) 孤儿浮层",
            "浮层内操作选择器是否限定在弹层作用域内，选中后旧浮层是否自动关闭",
        ),
        related_concepts=("ui-overlay-and-layout", "e2e-and-contract-testing"),
    ),
    PatternSpec(
        slug="anti-bypass-high-fidelity-testing",
        title="Anti-Bypass 防绕过与高保真端到端验证模式",
        domain="testing-qa",
        pattern_kind="anti-pattern",
        severity="critical",
        description="禁止用“本地环境问题”跳过页面红字或关键配置缺失，禁止用 API 直调替代 UI 保存闭环，禁止在检索未命中时偷偷换接口绕过。",
        keywords=("anti-bypass", "绕过", "keep-test-data", "round-trip", "webhook", "红字", "ui 保存", "自愈沉淀"),
        scenario="自动化测试遇到新建记录搜索不到、环境关键配置为空或保存按钮难定位时，脚本容易被“修绿”成跳过校验或直接调后端接口塞数据。",
        root_cause="把“用例跑绿”当成目标而非“暴露真实缺陷”，通过绕过前端交互或弱化断言掩盖了索引延迟、配置缺失和真实 UI Bug。",
        solution_points=(
            "核心写流程必须在 UI 端走完完整表单、保存与二次确认弹窗闭环，严禁 API 直调偷梁换柱；",
            "页面出现阻塞红字或 Webhook 等核心配置为空时立即失败，禁止默认归因于环境而跳过；",
            "新建数据后主搜索链路未命中即视为潜在同步缺陷，禁止静默切到列表遍历绕过；",
            "所有 E2E Runner 统一接入 `--keep-test-data` 数据清理/保留契约并沉淀失败自愈经验。",
        ),
        tradeoffs=(
            "严格防绕过会提高测试脆弱度暴露频率，要求更快修复底层不稳定因素；",
            "前期编写成本更高，但换来极低的线上漏测率。",
        ),
        checklist_items=(
            "核心写流程测试是否在 UI 端完整走完保存与确认闭环而非 API 直调替代",
            "遇到页面错误红字、ES 搜索未命中或关键配置为空时是否直接暴露失败而非绕过",
            "新增自动化测试是否遵守测试数据隔离与清理契约",
        ),
        related_concepts=("e2e-and-contract-testing", "elasticsearch-and-search", "security-and-sanitization"),
    ),
    PatternSpec(
        slug="websocket-resync-and-multinode-governance",
        title="WebSocket 多节点路由治理与 topicVersion 断线补偿模式",
        domain="backend-distributed",
        pattern_kind="engineering-pattern",
        severity="high",
        description="在高并发实时推送链路中，结合单调版本游标（topicVersion）、断线补发窗口与无阻塞分发队列避免消息静默丢失。",
        keywords=("websocket", "消息丢失", "topicversion", "resync", "多节点治理", "threadless", "实时网关"),
        scenario="移动端或弱网会议场景下 WebSocket 频繁瞬断重连，且后端采用多节点集群部署，容易出现消息乱序、漏推或单节点队列积压。",
        root_cause="单纯依赖长连接内存推送无法感知弱网半开连接丢包；重连后缺少单调版本号锚点时，客户端无从判断需要补拉哪些增量事件。",
        solution_points=(
            "为每个会话/主题维护单调递增 `topicVersion` 序列号，重连握手携带客户端最后确认版本触发增量补发；",
            "网关层采用无锁/低争用队列与多节点广播路由治理，消除单点热连接阻塞；",
            "超窗断线自动降级为全量快照重同步（Snapshot Resync），确保最终状态收敛。",
        ),
        tradeoffs=(
            "服务端需维护短周期消息回放缓冲区，增加一定内存或 Redis/Pulsar 成本；",
            "客户端需实现按版本号幂等去重与乱序重排。",
        ),
        checklist_items=(
            "实时推送协议是否包含单调版本号或序列号支持断线增量补发",
            "重连缺口超过缓冲窗口时是否具备全量快照 Resync 兜底路径",
        ),
        related_concepts=("websocket-high-concurrency", "pulsar-and-event-streaming"),
    ),
    PatternSpec(
        slug="event-driven-multimodal-screen-sampling",
        title="事件驱动的多模态共享屏幕采集与防抖抽帧模式",
        domain="ai-agent",
        pattern_kind="engineering-pattern",
        severity="high",
        description="摒弃固定频率盲目截图，结合画面变化检测、滚动稳定检测（scroll settle）、字幕遮罩与时间区间代表性配图选配控制多模态成本。",
        keywords=("视频采集", "共享屏幕", "video-collector", "scroll settle", "subtitle", "配图", "补图", "visualframe"),
        scenario="会议助手需要“看懂”共享屏幕里的 PPT、文档和代码，但持续高频送入多模态大模型会带来巨大 Token 费用和重复冗余帧。",
        root_cause="固定每秒截一张图在静止页面时浪费大量算力，而在快速滚动页面时又会抓到大量模糊半成品帧，干扰后续总结与配图选配。",
        solution_points=(
            "前置轻量像素/结构差分与字幕区遮罩（subtitle mask），过滤字幕跳动引起的伪画面变化；",
            "引入滚动稳定检测（scroll settle），待页面滚动停稳后再触发高价值关键帧采集；",
            "将截图上传超时与主推理链路解耦，并按时间闭区间为成果主题选配最具代表性的架构图/数据表画面。",
        ),
        tradeoffs=(
            "端侧或采集服务需要额外维护轻量状态机与帧缓存；",
            "差分阈值需针对代码编辑器、PPT 和表格等场景做实测标定。",
        ),
        checklist_items=(
            "多模态屏幕采集是否过滤了字幕区域噪点并等待滚动稳定后再抓帧",
            "图像上传/视觉推理超时是否与主文本理解链路解耦避免级联超时",
        ),
        related_concepts=("multimodal-video-capture", "voice-agent", "llm-structured-output-grounding"),
    ),
    PatternSpec(
        slug="zero-secret-persistence-and-observability",
        title="试调零明文凭证落盘与全副本可观测性防线",
        domain="security-auth",
        pattern_kind="anti-pattern",
        severity="critical",
        description="录制/回放工具严禁将明文 Token、Cookie 写入磁盘或日志；排查多副本服务指标时须核实覆盖全部副本，避免局部监控盲区。",
        keywords=("明文", "token", "cookie", "prometheus", "replicas", "副本", "webhook", "脱敏治理"),
        scenario="开发调试面板录制 HTTP 流程，或在预发/生产多副本环境中查看 Prometheus 监控指标与 Webhook 投递状态。",
        root_cause="把运行态鉴权头直接存入本地配置或经验包极易导致凭证泄露；排查指标时只看单实例或缺失副本聚合会把局部 OOM/超时掩盖掉。",
        solution_points=(
            "录制、日志与知识蒸馏全链路内置脱敏过滤器，自动拦截 Authorization/Cookie/API Key/内网域名并输出审计计数；",
            "Webhook 等安全集成必须覆盖真签发、重读脱敏掩码与密钥轮换全周期验证；",
            "多副本环境排障确认指标采集覆盖全部在线副本，不凭单节点正常下结论。",
        ),
        tradeoffs=(
            "脱敏后排障需依赖脱敏哈希或脱敏占位符对应关系，略微增加定位步骤；",
            "但在安全合规与个人知识资产长期可移植性上收益远大于成本。",
        ),
        checklist_items=(
            "日志、录制产物与知识沉淀文件是否确保零明文 Token / Cookie / 内网域名落盘",
            "多副本服务排障与压测是否确认监控指标覆盖了全部活跃副本",
        ),
        related_concepts=("security-and-sanitization", "e2e-and-contract-testing"),
    ),
)


DECISION_SPECS: Tuple[DecisionSpec, ...] = (
    DecisionSpec(
        slug="adr-okf-llm-wiki-over-pure-rag",
        title="ADR：长期复用知识采用编译型 OKF / LLM Wiki，而非纯向量 RAG",
        domain="knowledge-architecture",
        description="将长期演进的概念、工程模式与架构决策预编译为 OKF 0.2 Markdown + SQLite FTS5，按需回查原文，避免每次提问重复拼凑切片。",
        keywords=("okf", "llm wiki", "rag", "graphrag", "lightrag", "知识图谱"),
        context="随着文章、排障经验与项目演进增多，传统向量 RAG 面临跨文档多跳漏证据、切块丢失成立条件、结论过时难以修订等痛点。",
        decision="采用「原文只读 + 增量编译型 Markdown Wiki（OKF 0.2 元数据 + 双向链接 + Provenance）+ SQLite FTS5 毫秒检索」作为个人与 Agent 共享的知识内核。",
        alternatives_rejected=(
            "纯切块向量 RAG：每次查询临时重组，切块易割裂前提条件，缺少持续修订机制；",
            "重型全量 GraphRAG 社区重建：个人场景下 LLM 建图与全量更新成本过高且社区划分未必贴合业务视角。",
        ),
        tradeoffs=(
            "需要承担增量更新定位、断链与陈旧节点（staleness）巡检责任；",
            "实时高频变更状态（如在线任务进度）仍回查业务系统，不硬塞进静态 Wiki。",
        ),
        revisit_when=(
            "当语料规模突破十万级文档且纯关键词/图导航召回明显不足时，再叠加轻量混合向量召回层。",
        ),
        related_concepts=("rag-and-okf-wiki", "elasticsearch-and-search"),
        related_patterns=("zero-secret-persistence-and-observability",),
    ),
    DecisionSpec(
        slug="adr-openfga-rebac-over-opa",
        title="ADR：复杂协作权限采用 OpenFGA (ReBAC) 而非纯 OPA 策略引擎",
        domain="security-auth",
        description="针对文档/项目/工作空间等强层级继承与对象共享场景，选择基于关系图谱的 OpenFGA，而非以无状态策略评估见长的 OPA。",
        keywords=("openfga", "opa", "rebac", "权限系统", "权限模型"),
        context="协作型产品存在组织、空间、文件夹、文档、任务等多层嵌套共享关系，既需要单点鉴权也需要列表过滤（Search With Permissions）。",
        decision="选用 OpenFGA 实现 ReBAC（基于关系的访问控制）模型，并通过模块化授权模型与受控列表过滤策略落地。",
        alternatives_rejected=(
            "OPA（Open Policy Agent）：擅长无状态规则/属性判定（ABAC），但处理深层动态对象关系图时需将大量关系数据同步进内存，维护成本高。",
        ),
        tradeoffs=(
            "需要做好业务数据与关系元组（Tuple）的同步一致性；",
            "超大列表的 Search With Permissions 需结合业务索引预过滤控制延迟。",
        ),
        revisit_when=(
            "若未来出现大量与对象关系无关的动态风控/合规规则，可在网关层与 OPA 组合而非二选一。",
        ),
        related_concepts=("openfga-and-rebac-auth", "database-tx-and-consistency"),
        related_patterns=("transaction-es-consistency-and-projection",),
    ),
    DecisionSpec(
        slug="adr-deterministic-grounding-over-post-regex",
        title="ADR：移除后置正则语义裁判，转向确定性 Grounding 与自动化 Evals",
        domain="ai-agent",
        description="停止用不断膨胀的正则补丁猜测 LLM 语义是否正确，改为显式证据绑定、条目级裁剪与离线评测闭环。",
        keywords=("regex", "grounding", "evals", "json_schema", "judge", "grader", "结构化输出"),
        context="会议理解与会后成果迭代中，曾尝试通过后置正则检查决议词、条件词和伪置信度门禁来拦截幻觉，导致误杀率上升且规则互相打架。",
        decision="移除脆弱的后置正则语义裁判与伪置信度门禁；在协议层做好 strict json_schema 降级和单次纠偏，在证据层绑定显式来源引用，把质量守护交给包含 Datasets / Graders / Judges / Virtual Replayer 的离线 Evals。",
        alternatives_rejected=(
            "继续堆叠后置正则黑名单：维护熵增极快，无法覆盖自然口语变体，容易误伤正常总结。",
        ),
        tradeoffs=(
            "前期需要投入建设可回放的评测数据集与多维打分标准；",
            "线上需配合条目级软告警观测边界案例并持续反哺评测集。",
        ),
        revisit_when=(
            "仅在硬性合规红线（如脱敏、格式语法校验）保留确定性规则，语义判断持续交由 Evals + Grounding 演进。",
        ),
        related_concepts=("llm-structured-output-grounding", "llm-evaluation-and-replayer"),
        related_patterns=("llm-structured-output-resilience",),
    ),
    DecisionSpec(
        slug="adr-foreground-background-voice-architecture",
        title="ADR：Voice Agent 采用前后台分离架构并强制写工具 Write-Once",
        domain="ai-agent",
        description="实时语音通道专注低延迟交互，记忆整理与外部写操作下沉后台并配齐幂等防重机制。",
        keywords=("前后台分离", "write-once", "voice agent", "pipecat", "livekit", "mina"),
        context="语音会议助手既要求自然打断与低延迟应答，又要在对话过程中持续检索记忆和执行外部任务写入。",
        decision="采用前后台分离架构：前台实时管线（Pipecat/LiveKit）保障音视频低延迟互动，后台异步流水线处理长期记忆与结构化产出，所有写操作工具强制具备幂等键与 Write-Once 保护。",
        alternatives_rejected=(
            "全同步单链路 ReAct 循环：工具超时直接拖垮语音交互体验，且自动重试易导致重复写入。",
        ),
        tradeoffs=(
            "前后台状态同步与可观测性埋点设计更复杂，需要全链路 traceId 串联。",
        ),
        revisit_when=(
            "当原生端到端语音模型支持极低延迟内置可靠事务工具调用时，可重新评估简化编排层。",
        ),
        related_concepts=("voice-agent", "pipecat-and-realtime-pipeline", "foreground-background-memory"),
        related_patterns=("foreground-background-separation", "write-once-idempotent-tool-retry"),
    ),
    DecisionSpec(
        slug="adr-event-driven-screen-capture",
        title="ADR：共享屏幕多模态理解采用事件驱动抽帧而非固定频率截屏",
        domain="ai-agent",
        description="通过画面差分、字幕遮罩与滚动稳定检测精准捕捉有效帧，平衡视觉理解完整度与多模态推理成本。",
        keywords=("视频采集", "共享屏幕", "video-collector", "scroll settle", "visualframe", "多模态"),
        context="会议共享屏幕大部分时间画面静止或处于快速翻页/滚动状态，定时截屏既浪费视觉模型费用又引入大量无效噪声帧。",
        decision="引入事件驱动的多阶段视频采集器：先做区域遮罩与变化检测，再等待滚动稳定（scroll settle）捕获清晰关键帧，并将图像上传超时与主推理链路解耦。",
        alternatives_rejected=(
            "固定每秒截屏送 VLM：成本随会议时长线性飙升，且高比例为重复帧或模糊过渡帧。",
        ),
        tradeoffs=(
            "增加了采集端变化检测与状态判定复杂度，需要针对代码、PPT、白板做阈值调优。",
        ),
        revisit_when=(
            "若未来原生实时视频理解模型推理成本下降一个数量级且自带帧去重，可简化前置抽帧层。",
        ),
        related_concepts=("multimodal-video-capture", "voice-agent"),
        related_patterns=("event-driven-multimodal-screen-sampling",),
    ),
    DecisionSpec(
        slug="adr-anti-bypass-high-fidelity-qa",
        title="ADR：自动化验收坚持 UI 真实闭环与 Anti-Bypass 零妥协原则",
        domain="testing-qa",
        description="所有关键写操作和浮层交互必须在真实 UI + 真实后端投影链路验收，宁可暴露不稳定也不允许绕过式“修绿”。",
        keywords=("anti-bypass", "round-trip", "keep-test-data", "elementfrompoint", "k6", "projection"),
        context="复杂桌面端与多视图后端系统中，偷懒跳过错误横幅或用 API 直调代替 UI 保存曾导致多个线上级缺陷漏测。",
        decision="确立 Anti-Bypass 工程纪律：UI 保存必须走完二次弹窗闭环，浮层必查 elementFromPoint，写后必查列表/侧栏投影与反向排除，所有新增 Runner 强制遵守数据契约并沉淀自愈经验。",
        alternatives_rejected=(
            "纯后端单测 + 宽松 UI 冒烟：无法发现 z-index 遮挡、孤儿浮层、ES 同步漏查和前后端参数错位。",
        ),
        tradeoffs=(
            "执行耗时与环境维护成本高于纯单元测试，需要分层运行（PR 轻量契约 + 完整 E2E/k6）。",
        ),
        revisit_when=(
            "在保持核心主链路高保真的前提下，持续通过契约单测与 k6 压测把可下沉校验左移。",
        ),
        related_concepts=("e2e-and-contract-testing", "ui-overlay-and-layout", "database-tx-and-consistency"),
        related_patterns=("anti-bypass-high-fidelity-testing", "ui-overlay-isolation-and-anti-occlusion", "transaction-es-consistency-and-projection"),
    ),
)


# --- Noise Filtering & Markdown Structural Extraction Helpers ---

HEADING_RE = re.compile(r"^#{2,3}\s+(.+)$", re.MULTILINE)
TRADEOFF_RE = re.compile(
    r"([^。！？\n]{10,140}(?:取舍|代价|痛点|边界|缺点|难点|禁止|必须|防止|避免|前提|局限)[^。！？\n]{4,120}[。！？]?)"
)
COMMIT_COUNT_SUFFIX_RE = re.compile(r"（\d+\s*次提交）\s*$")
BARE_LEADING_NUM_RE = re.compile(r"^(?:\d+(?:\.\d+)*[\.、):：]\s*|[一二三四五六七八九十]+[、.．]\s*)")
RAW_COMMIT_LINE_RE = re.compile(
    r"^(?:\d{4}-\d{2}-\d{2}\s+)?(?:\[[^\]]+\]\s*)?(?:feat|fix|chore|refactor|perf|test|docs|ci|build|style)(?:\([^)]+\))?!?:",
    re.IGNORECASE,
)
AUTO_CMD_NOISE_TITLE_RE = re.compile(r"^\s*\[自愈沉淀\]\s*\[CONTRACT-CHECK\]", re.IGNORECASE)
AUTO_CMD_NOISE_BODY_RE = re.compile(
    r"^\s*回归验证命令\s*[:：]\s*(?:\./node_modules/\.bin/|npx\s+|npm\s+run\s+|node\s+scripts/)",
    re.IGNORECASE,
)

META_HEADINGS_SKIP = frozenset(
    {
        "参考资料",
        "背景",
        "总结",
        "结语",
        "目录",
        "前言",
        "引言",
        "关于本指南",
        "先看视频",
        "问题现象",
        "关键实践与取舍",
        "值得写成博客的切入点",
        "代表性演进记录（仅脱敏主题）",
        "代表性演进记录",
        "常见问题与漏检模式 (miss pattern)",
        "必查防线与解法要点 (must check)",
        "脱敏实践背景 (evidence)",
        "实践背景 (evidence)",
        "来源溯源 (provenance)",
        "双向关联网络",
        "核心定义与边界",
        "核心机制与知识骨架",
        "实践边界与关键取舍",
        "个人认知与实践演进时间线",
    }
)


def is_knowledge_source(source: Dict[str, Any]) -> bool:
    """Return True if source participates in knowledge cards & blog scoring.

    `git_theme_7d` and `git_theme_30d` are kept exclusively for weekly review
    window statistics; only `git_theme_cluster` participates in knowledge cards
    and blog ideas to eliminate 3x duplicate commit/source inflation.
    """
    return source.get("source_kind") not in ("git_theme_7d", "git_theme_30d")


def is_auto_command_noise(source: Dict[str, Any]) -> bool:
    """Detect repetitive auto-healed shell-command entries (`[自愈沉淀] [CONTRACT-CHECK]`)."""
    title = (source.get("title") or "").strip()
    if AUTO_CMD_NOISE_TITLE_RE.match(title):
        return True
    meta = source.get("metadata") or {}
    must = str(meta.get("must_check") or "").strip()
    if must and AUTO_CMD_NOISE_BODY_RE.match(must) and len(must) < 240:
        return True
    return False


def extract_key_headings(markdown: str, limit: int = 8, source_kind: str = "") -> List[str]:
    """Extract informative H2/H3 section headings while filtering meta-headings and noise."""
    if source_kind.startswith("git_theme"):
        return []
    out: List[str] = []
    for m in HEADING_RE.finditer(markdown or ""):
        raw_h = m.group(1).strip()
        if "|" in raw_h or "---" in raw_h:
            continue
        h = re.sub(r"[`*_\[\]]+", "", raw_h).strip()
        h = BARE_LEADING_NUM_RE.sub("", h).strip()
        if not h or len(h) < 4:
            continue
        if h.lower() in META_HEADINGS_SKIP:
            continue
        if COMMIT_COUNT_SUFFIX_RE.search(h) or RAW_COMMIT_LINE_RE.match(h):
            continue
        if h not in out:
            out.append(h)
        if len(out) >= limit:
            break
    return out


def extract_tradeoff_sentences(markdown: str, limit: int = 4, source_kind: str = "") -> List[str]:
    """Extract concise trade-off / constraint insights, filtering git commits, numbers, and tables."""
    if source_kind.startswith("git_theme"):
        return []
    clean = re.sub(r"```[\s\S]*?```", "", markdown or "")
    clean = re.sub(r"!\[[^\]]*\]\([^\)]*\)", "", clean)
    clean = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", clean)
    # Remove markdown table lines completely so table fragments never leak into insights
    non_table_lines = [
        ln for ln in clean.splitlines() if not (ln.strip().startswith("|") and "|" in ln.strip()[1:])
    ]
    clean = "\n".join(non_table_lines)
    clean = re.sub(r"[#*>|`]", "", clean)

    out: List[str] = []
    for m in TRADEOFF_RE.finditer(clean):
        sent = re.sub(r"\s+", " ", m.group(1)).strip(" -•:：")
        sent = BARE_LEADING_NUM_RE.sub("", sent).strip()
        if len(sent) < 18 or len(sent) > 170:
            continue
        if RAW_COMMIT_LINE_RE.match(sent) or re.match(r"^\d{4}-\d{2}-\d{2}\b", sent):
            continue
        if "|" in sent or "---" in sent:
            continue
        if sent not in out:
            out.append(sent)
        if len(out) >= limit:
            break
    return out


_ASCII_ONLY_RE = re.compile(r"^[a-z0-9_./+-]+$")


def keyword_present(text: str, kw_lower: str) -> bool:
    """Match ASCII keywords with word boundaries to avoid collisions like 'rag' in 'coverage'."""
    if not text or not kw_lower:
        return False
    if _ASCII_ONLY_RE.match(kw_lower):
        return re.search(rf"(?<![a-z0-9]){re.escape(kw_lower)}(?![a-z0-9])", text) is not None
    return kw_lower in text


def match_score(source: Dict[str, Any], keywords: Tuple[str, ...]) -> int:
    """Score how strongly a sanitized source supports a concept/pattern/decision/topic.

    Incorporates `source_id`, `metadata.slug`, `title`, `tags`, `summary`, and body head.
    """
    title = (source.get("title") or "").lower()
    source_id = (source.get("source_id") or "").lower()
    meta = source.get("metadata") or {}
    slug = str(meta.get("slug") or meta.get("theme_slug") or "").lower()
    tags = " ".join(source.get("tags") or []).lower()
    summary = (source.get("summary") or "").lower()
    body_head = (source.get("body_markdown") or "")[:4000].lower()

    score = 0
    for kw in keywords:
        k = kw.lower()
        if not k:
            continue
        if keyword_present(title, k):
            score += 6
        if (slug and keyword_present(slug, k)) or (source_id and keyword_present(source_id, k)):
            score += 5
        if keyword_present(tags, k):
            score += 5
        if keyword_present(summary, k):
            score += 3
        if len(k) >= 3 and keyword_present(body_head, k):
            score += 1
    return score


# --- Dynamic Candidate Concept Discovery ---

GENERIC_IGNORED_TAGS = frozenset(
    {
        "post",
        "posts",
        "project",
        "projects",
        "note",
        "notes",
        "inbox-note",
        "inbox-reflection",
        "git-cluster",
        "git-theme",
        "30d",
        "7d",
        "general",
        "general-engineering",
        "engineering-lesson",
        "ops-triage",
        "api-boundary",
        "data-fidelity",
        "overlay-lifecycle",
        "ui-layout",
        "selector-scope",
        "high",
        "critical",
        "medium",
        "low",
        "all",
        "技术",
        "总结",
        "复盘",
        "随笔",
        "博客",
        "原创",
        "翻译",
        "译文",
        "专栏",
        "实践",
        "工程实践",
        "ai-agent",
        "backend-distributed",
        "testing-qa",
        "frontend-ui",
        "security-auth",
        "knowledge-architecture",
        "personal-blog-aster",
        "ai-meeting-assistant",
        "perf-contract-suite",
        "qq-companion-bot",
        "template-center",
        "meeting",
        "juejin archive",
        "project archive",
        "后端",
        "前端",
        "阅读",
        "个人项目",
        "人工智能",
        "资讯",
        "产品",
        "设计",
        "开源框架",
        "工程效率",
        "apply",
    }
)


def _slugify_candidate(label: str) -> str:
    ascii_part = re.sub(r"[^a-z0-9]+", "-", label.strip().lower()).strip("-")
    if ascii_part and len(ascii_part) >= 2:
        return ascii_part[:48]
    cjk_part = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "-", label.strip().lower()).strip("-")
    return f"topic-{cjk_part[:36]}" if cjk_part else "topic-candidate"


def discover_dynamic_concepts(
    sources: List[Dict[str, Any]],
    covered_source_ids: Set[str],
    existing_specs: Iterable[ConceptSpec] = CONCEPT_SPECS,
    max_candidates: int = 5,
) -> List[Tuple[ConceptSpec, List[Dict[str, Any]]]]:
    """Discover recurring uncovered themes from tags, inbox notes, and git clusters.

    Promotes topics appearing in >= 2 distinct uncovered/lightly-covered sources
    (or an uncovered git_theme_cluster with >= 5 commits) into `status: draft`
    candidate Concept cards.
    """
    existing_slugs = {s.slug for s in existing_specs}
    existing_kw_pool: Set[str] = set()
    for s in existing_specs:
        existing_kw_pool.add(s.slug.lower())
        for kw in s.keywords:
            existing_kw_pool.add(kw.lower())
        for tg in s.tags:
            existing_kw_pool.add(tg.lower())

    # Group non-noise knowledge sources that aren't strongly covered by curated concepts
    uncovered = [
        s
        for s in sources
        if is_knowledge_source(s)
        and not is_auto_command_noise(s)
        and s["source_id"] not in covered_source_ids
    ]
    if not uncovered:
        return []

    tag_buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    tag_display: Dict[str, str] = {}

    for src in uncovered:
        seen_norm: Set[str] = set()
        for raw_tag in src.get("tags") or []:
            t = str(raw_tag).strip()
            low = t.lower()
            if len(t) < 2 or low in GENERIC_IGNORED_TAGS or low in existing_kw_pool:
                continue
            if any(low == ek or (len(low) >= 4 and low in ek) for ek in existing_kw_pool):
                continue
            if low not in seen_norm:
                seen_norm.add(low)
                tag_buckets[low].append(src)
                tag_display.setdefault(low, t)

    candidates: List[Tuple[ConceptSpec, List[Dict[str, Any]]]] = []
    used_slugs = set(existing_slugs)

    # 1. Promote recurring tags with >= 2 distinct uncovered sources
    ranked_tags = sorted(
        ((k, v) for k, v in tag_buckets.items() if len(v) >= 2),
        key=lambda kv: (-len(kv[1]), kv[0]),
    )
    for norm_tag, matched in ranked_tags:
        if len(candidates) >= max_candidates:
            break
        display = tag_display[norm_tag]
        slug = _slugify_candidate(display)
        if slug in used_slugs:
            continue
        used_slugs.add(slug)
        dom_counts = Counter(s.get("domain") or "general-engineering" for s in matched)
        domain = dom_counts.most_common(1)[0][0]
        if domain not in DOMAIN_LABELS:
            domain = "general-engineering"
        # Pick neighbor curated concepts from the same domain to avoid orphan nodes
        related = tuple(
            s.slug for s in existing_specs if s.domain == domain
        )[:2] or ("rag-and-okf-wiki",)

        spec = ConceptSpec(
            slug=slug,
            title=f"候选概念：{display}",
            domain=domain,
            description=(
                f"由动态候选发现引擎从 {len(matched)} 份尚未归类的原始来源中自动聚合的主题「{display}」，"
                "建议人工审阅后补充定义或合并至既有概念卡片。"
            ),
            keywords=(display, norm_tag),
            tags=(display, "candidate-concept", domain),
            related_concepts=related,
            is_dynamic=True,
        )
        candidates.append((spec, matched))

    # 2. Promote uncovered high-frequency git_theme_cluster (>= 5 commits in 30d)
    for src in uncovered:
        if len(candidates) >= max_candidates:
            break
        if src.get("source_kind") != "git_theme_cluster":
            continue
        meta = src.get("metadata") or {}
        if int(meta.get("commits_30d", 0)) < 5:
            continue
        tslug = str(meta.get("theme_slug") or "").strip()
        tlabel = str(meta.get("theme_label") or src["title"]).strip()
        if not tslug or tslug == "general-engineering-iteration":
            continue
        slug = _slugify_candidate(tslug)
        if slug in used_slugs:
            continue
        used_slugs.add(slug)
        domain = src.get("domain") if src.get("domain") in DOMAIN_LABELS else "general-engineering"
        related = tuple(s.slug for s in existing_specs if s.domain == domain)[:2] or ("rag-and-okf-wiki",)
        spec = ConceptSpec(
            slug=slug,
            title=f"候选概念：{tlabel}",
            domain=domain,
            description=(
                f"近 30 天跨仓库高频工程主题（{meta.get('commits_30d', 0)} 次提交）自动晋升的候选概念卡，"
                "建议沉淀核心机制与边界后转为正式 Concept。"
            ),
            keywords=(tslug, tlabel),
            tags=(tlabel, "candidate-concept", "git-cluster"),
            related_concepts=related,
            is_dynamic=True,
        )
        candidates.append((spec, [src]))

    return candidates
