# Personal OKF / LLM Wiki 架构设计文档

本文档说明个人版 OKF 0.2 / LLM Wiki 知识蒸馏与复盘引擎的分层架构、数据契约、脱敏安全边界与演进权衡。

## 1. 核心设计理念

引擎直接实践 **OKF 0.2（Open Knowledge Format）** 与 **编译型 LLM Wiki** 的三项工程原则：

1. **原文只读，知识页预编译**：把多源零散素材提前编译成带 YAML frontmatter、双向链接和来源溯源（Provenance）的 Markdown 卡片，供人类和 AI Agent 复用，而不是每次查询临时拼凑碎片。
2. **元数据先于正文（渐进式读取）**：每份 `vault/` 卡片头部携带 `okf_version`、`type`、`confidence`、`sources_count`、`source_latest_at`、`last_verified` 与 `provenance`，程序和人可先看信任信号再决定是否展开正文。
3. **零重依赖与强脱敏可移植性**：仅依赖 Python 3 标准库与 SQLite FTS5，脱离任何企业内网、外部向量库或重型前端构建链；所有入库与落盘文本必须过 7 层脱敏清洗与 `lint` 零泄露复核。

---

## 2. 系统总体架构

```mermaid
flowchart LR
    subgraph Sources["只读外部与本地来源 (Read-Only)"]
        S1["Aster public-content.json"]
        S2["Experience Packs (JSON/MD)"]
        S3["Git Log Subjects (7d/30d)"]
        S4["Personal inbox/*.md"]
    end

    subgraph Ingest["增量采集与安全脱敏层"]
        Guard["Forbidden Path Guard\n(拒绝 .env / 密钥 / 源码)"]
        San["7-Layer Sanitizer\n(域名/IP/Token/路径/代号)"]
        Hash["SHA-256 Incremental Hash"]
    end

    subgraph Core["SQLite FTS5 + OKF 0.2 编译内核"]
        DB[("SQLite + CJK/EN FTS5\nsources / wiki_pages / wiki_links")]
        Comp["WikiCompiler\n(local 确定性 | optional llm)"]
        Lint["Wiki Linter\n(断链 / 孤岛 / 陈旧 / 泄露复核)"]
    end

    subgraph Vault["一等公民产物 (vault/ & data/)"]
        V1["concepts/*.md"]
        V2["patterns/*.md"]
        V3["decisions/*.md (ADR)"]
        V4["INDEX.md & LOG.md"]
        G1["data/graph.json"]
    end

    subgraph Gen["高复利生成器与工作台"]
        G_Rev["周度复盘 + 300字感悟"]
        G_Blog["博客空白选题池 + 3篇大纲"]
        G_Pit["PR 前领域避坑自查清单"]
        CLI["wiki_cli.py"]
        Web["Zero-Dep Web Workbench\n(:8790)"]
    end

    S1 & S2 & S3 & S4 --> Guard --> San --> Hash --> DB
    DB --> Comp --> V1 & V2 & V3 & V4 & G1
    Comp --> DB
    V1 & V2 & V3 & G1 --> Lint
    DB --> G_Rev & G_Blog & G_Pit --> DB
    DB & G1 & Lint --> CLI & Web
```

---

## 3. 脱敏清洗与增量幂等时序

```mermaid
sequenceDiagram
    participant U as User / CLI / Web
    participant Ing as Ingestors (Read-Only)
    participant San as Sanitizer
    participant DB as SQLite Store
    participant Lint as Wiki Linter

    U->>Ing: ingest()
    Ing->>Ing: is_forbidden_path() 拦截 .env / 密钥 / 源码
    Ing->>San: sanitize_text(title, summary, body, tags, meta)
    San-->>Ing: cleaned_text + redactions_by_category
    Ing->>Ing: content_hash = SHA256(cleaned_payload)
    Ing->>DB: get_source_hash(source_id)
    alt hash 未变化
        DB-->>Ing: status = skipped (零重复写入)
    else 新增或变更
        Ing->>DB: upsert_source() + 更新 sources_fts
        DB-->>Ing: status = inserted / updated
    end
    Ing->>DB: record_run() + add_audit_log()
    U->>Lint: lint_wiki()
    Lint->>San: audit_text_for_leaks(vault/**/*.md + graph.json)
    San-->>Lint: 必须为 0 泄露，否则健康分扣罚并退出非 0
```

---

## 4. 存储与检索数据模型

```mermaid
erDiagram
    SOURCES {
        text source_id PK
        text ingestor
        text source_kind
        text title
        text domain
        text content_hash
        int sanitized_redactions
        text last_ingested_at
    }
    WIKI_PAGES {
        text page_id PK
        text page_type
        text slug
        text title
        text domain
        text confidence
        int sources_count
        text updated_at
        text last_verified
    }
    WIKI_LINKS {
        text source_page_id FK
        text target_page_id FK
        text relation
        real weight
    }
    INGEST_RUNS {
        int run_id PK
        text action
        text mode
        int ingested_count
        int skipped_count
        int total_redactions
        text finished_at
    }

    SOURCES ||--o{ WIKI_PAGES : "provenance cites"
    WIKI_PAGES ||--o{ WIKI_LINKS : "outgoing / backlinks"
```

### 中英文混合 SQLite FTS5 实现细节

SQLite 内置的 `unicode61` 分词器按空白与标点切分英文单词，但会把连续汉字视为单个长词导致中文短语无法命中。为此，`wiki_engine/store.py` 在纯标准库中实现了 `build_search_tokens()`：

- 保留完整英文及技术标识词元（含按 `-_/.` 拆分的子词元，例如 `json_schema` -> `json_schema json schema`）；
- 对连续中文文本自动生成单字（unigram）+ 双字（bigram）词元；
- 查询时通过 `build_fts_query()` 将用户中英文混合输入转为等价 FTS5 `MATCH` 表达式，并用 `bm25()` 排序输出上下文高亮片段。

---

## 5. 关键工程权衡

| 设计维度 | 当前方案 | 权衡与适用边界 |
|---|---|---|
| 蒸馏模式 | 默认确定性 `local` 引擎 + 可选 `urllib` LLM 增强 | 零 API 依赖确保离线 100% 稳定可复现；如需更自由的跨文档改写，配置 `WIKI_LLM_*` 即可无缝切换 |
| 外部仓库采集 | 只读 `git log --no-merges --pretty=format:%ad%x1f%s` | 绝不读取源码正文和 diff，天然避免把企业专有代码带入个人知识库 |
| 知识图谱渲染 | 原生 SVG 确定性力导向 + 领域聚类布局 | 零第三方 JS 包、零构建步骤、完全离线加载；适用于百级到千级个人知识节点 |
| 脱敏策略 | 入库清洗 + 出库前二次清洗 + `lint` 全仓泄露扫描 | 三道防线保证即便配置变更或启用外部 LLM，也不会把内网信息写入 `vault/` |
