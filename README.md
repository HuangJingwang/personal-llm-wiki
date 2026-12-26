# Personal OKF / LLM Wiki — 个人知识蒸馏与复盘引擎

> **“RAG 像解释器，LLM Wiki 像编译器；编译后的 OKF 0.2 Markdown 是人类与 AI 共享的一等公民，SQLite FTS5 是高速检索引擎。”**

一套完全脱离企业内网绑定、**零第三方重依赖**（纯 Python 3 标准库 + SQLite FTS5 + 原生 HTML/CSS/JS）、离线 100% 可用的个人长期知识复利引擎。自动把分散在个人博客、脱敏工程经验、近期 Git 演进主题与随手 `inbox/` 笔记中的高价值知识，增量编译成带双向链接（`[[wikilink]]`）、来源溯源（Provenance）和信任信号的 OKF 0.2 个人知识库，并一键产出周度复盘、博客空白选题大纲与 PR 前避坑自查清单。

---

## 核心特性

1. **只读增量采集 + 强脱敏防线 (`wiki_engine/ingestors/` + `sanitizer.py`)**
   - **多源只读**：支持个人博客 `public-content.json`、结构化/Markdown 经验包、Git 提交主题聚合（仅读 `git log` 标题，绝不触碰源码原文）和本地 `inbox/*.md`。
   - **内容哈希增量追踪**：SQLite `sources` 表持久化 `content_hash`，重复运行幂等跳过未变更源。
   - **7 层确定性脱敏清洗（Sanitizer）**：自动拦截并脱敏配置的内网域名（`*.corp`、`*.internal`、`*.lan` 及自定义企业内网域名）、RFC1918 内网 IP、Bearer/JWT/API Key/Cookie/密码、本地隐私路径（`/Users/...`）、内部接口路径与企业私有代号，并记录每轮分类脱敏计数；硬性拒绝读取 `.env`、密钥文件与业务源码文件。

2. **OKF 0.2 / LLM Wiki 增量编译内核 (`compiler.py` + `store.py` + `linter.py`)**
   - 编译输出一等公民 Markdown 卡片：
     - `vault/concepts/<slug>.md`：核心技术概念、机制骨架、认知演进时间线、双向链接与来源溯源表；
     - `vault/patterns/<slug>.md`：可复用工程模式 & 反模式（场景、根因、解法要点、权衡取舍、PR 自查项）；
     - `vault/decisions/<slug>.md`：个人架构决策记录 ADR（背景、决策、放弃的备选、代价与重新评估条件）；
     - `vault/INDEX.md` & `vault/LOG.md`：OKF 0.2 全局目录、拓扑统计与变更日志；
     - `data/graph.json`：知识图谱节点、加权双向边与领域社区聚类。
   - **双模式蒸馏**：默认 `local` 模式（确定性、零费用、100% 离线）；可选 `llm` 模式（标准库 `urllib` 接入任意 OpenAI-compatible Endpoint，出站与入站均过脱敏器）。
   - **中英文混合 SQLite FTS5**：内置 CJK unigram/bigram + 英文词元索引，毫秒级精准检索中文短语与英文技术术语。
   - **Wiki 健康巡检器（`lint`）**：自动排查断链 `[[wikilink]]`、孤岛节点、缺失 Provenance、长期未更新主题（staleness）以及全库脱敏泄露复核（0 容忍）。

3. **三大高复利生成器 (`wiki_engine/generators/`)**
   - **周度复盘与个人感悟 (`review`)**：生成结构化周报 + 约 300 字个人感悟 + 核心突破/踩坑沉淀/下周聚焦（落盘 `vault/reviews/`）。
   - **博客选题池与写作大纲 (`blog-ideas`)**：交叉比对近期高频工程主题/经验包与已发布博客，挖掘高含金量空白主题，按 `practical-tech-writing` 风格生成优先级选题池 + 3 篇可直接动笔的深度写作大纲（落盘 `vault/drafts/`）。
   - **领域反模式 / PR 前避坑自查清单 (`pitfalls`)**：按领域与风险等级（`CRITICAL`/`HIGH`/`MEDIUM`）蒸馏可勾选自查清单（落盘 `vault/checklists/`）。

4. **杂志感零依赖 Web 工作台 (`server.py` + `web/`)**
   - 支持亮色（温润纸感）/ 暗色（深墨质感）一键切换，内置四大视图：**知识图谱**（交互式 SVG 力导向聚类图）、**Wiki 阅读与 FTS5 检索**（可点 `[[wikilink]]` + 右侧 Backlinks 与 Provenance）、**复盘与博客工坊**（可勾选自查清单 + 一键复制 Markdown + 一键重新蒸馏）、**留痕与健康审计**。

---

## 快速开始

### 环境要求

- Python 3.9+（仅依赖标准库与内置 SQLite FTS5，无需 `pip install` 任何第三方包）

### 1. 配置本地数据源

复制模板并按本机实际路径创建 `config.local.json`（已被 `.gitignore` 忽略，绝不会提交到 Git）：

```bash
cp config.example.json config.local.json
```

### 2. 一键完成首轮完整蒸馏

```bash
python3 wiki_cli.py distill --days 7
```

或分步执行：

```bash
python3 wiki_cli.py ingest          # 只读增量采集 + 脱敏清洗
python3 wiki_cli.py compile         # 编译 OKF 0.2 Markdown + graph.json + INDEX.md
python3 wiki_cli.py review --days 7 # 生成周度复盘与 300 字个人感悟
python3 wiki_cli.py blog-ideas      # 识别未写博客空白选题 + 生成 3 篇深度大纲
python3 wiki_cli.py pitfalls        # 生成全领域 PR 前避坑清单（可用 --domain 过滤）
python3 wiki_cli.py lint            # 健康巡检：断链 / 孤岛 / 陈旧主题 / 脱敏泄露复核
python3 wiki_cli.py stats           # 查看拓扑与脱敏统计
```

### 3. 毫秒级中英文 FTS5 检索

```bash
python3 wiki_cli.py search "前后台分离"
python3 wiki_cli.py search "OKF" --type concept
python3 wiki_cli.py search "死锁 ES"
```

### 4. 启动交互式 Web 工作台

```bash
python3 wiki_cli.py serve --port 8790
# 浏览器打开 http://127.0.0.1:8790
```

### 5. 可选：启用 LLM 深度增强模式

```bash
export WIKI_LLM_BASE_URL="https://api.openai.com/v1"
export WIKI_LLM_API_KEY="your-api-key"
export WIKI_LLM_MODEL="gpt-4o-mini"

python3 wiki_cli.py distill --mode llm
```

> 若未设置环境变量或接口不可达，引擎会自动平滑回退到确定性 `local` 模式；且所有出站 Prompt 与入站结果均会经过 `Sanitizer` 清洗。

---

## 目录结构

```text
personal-llm-wiki/
├── wiki_cli.py                 # 统一 CLI 入口
├── config.example.json         # 可移植配置模板（零内网绑定）
├── inbox/                      # 随手丢入读书笔记/工程随笔 Markdown
├── wiki_engine/
│   ├── config.py               # 配置加载与路径解析
│   ├── sanitizer.py            # 7 层隐私脱敏管线 + 泄露审计
│   ├── store.py                # SQLite + FTS5（CJK+EN 分词）存储层
│   ├── taxonomy.py             # 双语领域概念/模式/ADR 锚点与结构抽取器
│   ├── compiler.py             # OKF 0.2 Markdown 编译器 + graph.json 构建
│   ├── linter.py               # Wiki 健康度巡检器（0-100 评分）
│   ├── llm_client.py           # 可选 OpenAI-compatible 标准库客户端
│   ├── server.py               # 零依赖 HTTP API 与静态工作台服务
│   ├── ingestors/              # aster / experience / git_theme / inbox 只读采集器
│   └── generators/             # weekly_review / blog_ideas / pitfalls_checklist
├── web/                        # 原生 HTML/CSS/JS 杂志感工作台
├── vault/                      # 编译后的 OKF 0.2 Markdown 知识库（一等公民）
│   ├── INDEX.md
│   ├── LOG.md
│   ├── concepts/
│   ├── patterns/
│   ├── decisions/
│   ├── reviews/
│   ├── drafts/
│   └── checklists/
├── data/                       # graph.json & 运行态 wiki.db（DB 已 gitignore）
├── skills/personal-llm-wiki/   # 配套 Antigravity Skill
├── docs/ARCHITECTURE.md        # 详细架构说明与 Mermaid 图
└── tests/                      # 完整单元测试与 HTTP API 集成测试
```

---

## 运行测试

```bash
python3 -m unittest discover -s tests -v
```

更多架构细节与数据流图请参见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。
