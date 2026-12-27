# Personal OKF / LLM Wiki — 个人知识蒸馏与复盘引擎

> **“RAG 像解释器，LLM Wiki 像编译器；编译后的 OKF 0.2 Markdown 是人类与 AI 共享的一等公民，SQLite FTS5 + 图谱 PPR 混合检索是零依赖本地引擎。”**

[![CI](https://github.com/HuangJingwang/personal-llm-wiki/actions/workflows/ci.yml/badge.svg)](https://github.com/HuangJingwang/personal-llm-wiki/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/HuangJingwang/personal-llm-wiki?color=2d56c8)](https://github.com/HuangJingwang/personal-llm-wiki/releases/latest)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](#快速开始)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-zero%20stdlib%20only-brightgreen.svg)](#核心特性)
[![License: MIT](https://img.shields.io/badge/license-MIT-yellow.svg)](LICENSE)

[项目介绍](https://www.asterh.me/projects/personal-llm-wiki) · [架构深挖文章](https://www.asterh.me/posts/personal-llm-wiki-design) · [更新日志](CHANGELOG.md)

![Personal OKF / LLM Wiki Web 工作台实景](docs/assets/workbench-preview.png)

一套完全脱离企业内网绑定、**零第三方重依赖**（纯 Python 3 标准库 + SQLite FTS5 + 原生 HTML/CSS/JS）、离线 100% 可用的个人长期知识复利引擎。自动把分散在个人博客、脱敏工程经验、近期 Git 演进主题与随手 `inbox/` 笔记中的高价值知识，增量编译成带双向链接（`[[wikilink]]`）、来源溯源（Provenance）和信任信号的 OKF 0.2 个人知识库，并一键产出周度复盘、博客空白选题大纲、PR 前避坑自查清单，以及供 AI Coding Agent 直接消费的 `llms.txt` 与 Context Pack。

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
   - **混合检索（FTS5 BM25 + HippoRAG PPR + RRF）**：内置 CJK unigram/bigram + 英文词元 FTS5 索引，与知识图谱上的个性化 PageRank（Personalized PageRank）多跳扩散通过 RRF（`k=60`）融合排序，无需外部向量库或 GPU 即可召回跨概念关联页面。
   - **AI 一等公民接口（Graph-RAG Q&A + `llms.txt` + Context Pack）**：提供 `POST /api/ask`（与 `wiki_cli.py ask`）离线/在线可溯源问答、`GET /api/llms.txt`（与 `wiki_cli.py llms-txt`）标准目录，以及按页面/领域一键导出的限长 AI Context Pack（`/api/export/context-pack`）。
   - **Wiki 健康巡检器（`lint`）**：自动排查断链 `[[wikilink]]`、孤岛节点、缺失 Provenance、长期未更新主题（staleness）以及全库脱敏泄露复核（0 容忍）。

3. **三大高复利生成器 (`wiki_engine/generators/`)**
   - **周度复盘与个人感悟 (`review`)**：生成结构化周报 + 约 300 字个人感悟 + 核心突破/踩坑沉淀/下周聚焦（落盘 `vault/reviews/`）。
   - **博客选题池与写作大纲 (`blog-ideas`)**：交叉比对近期高频工程主题/经验包与已发布博客，挖掘高含金量空白主题，按 `practical-tech-writing` 风格生成优先级选题池 + 3 篇可直接动笔的深度写作大纲（落盘 `vault/drafts/`）。
   - **领域反模式 / PR 前避坑自查清单 (`pitfalls`)**：按领域与风险等级（`CRITICAL`/`HIGH`/`MEDIUM`）蒸馏可勾选自查清单（落盘 `vault/checklists/`）。

4. **暖纸编辑台风格零依赖 Web 工作台 (`server.py` + `web/`)**
   - 支持亮色（温润纸感）/ 暗色（深墨质感）一键切换、全局 `⌘K / Ctrl+K` 命令面板与移动优先 0px 溢出阅读体验，内置四大视图：**知识图谱**（可拖拽聚类图 + 领域筛选）、**Wiki 阅读与混合检索**（可点 `[[wikilink]]` + 实时溯源问答 + 一键导出 AI Context Pack）、**复盘与博客工坊**（可勾选自查清单 + 一键复制 Markdown）、**留痕与健康审计**（一键在线 Lint）。

---

## 快速开始

### 环境要求

- Python 3.10+（仅依赖标准库与内置 SQLite FTS5，无需 `pip install` 任何第三方包）

### 1. 一键同步个人博客并完成首轮蒸馏（推荐）

无需手改配置，直接指向你的博客导出文件（如 Aster `public-content.json`），默认仅同步已发布的公开内容并自动过 7 层脱敏：

```bash
# 单次同步并编译 + 生成周报 / 选题 / 避坑清单 + 健康巡检
python3 wiki_cli.py sync-blog /path/to/public-content.json --distill

# 若希望记住该路径到已被 gitignore 的 config.local.json：
python3 wiki_cli.py sync-blog /path/to/public-content.json --save-local-config --distill
```

或者复制模板自定义多数据源（`config.local.json` 已被 `.gitignore` 忽略，绝不会提交到 Git）：

```bash
cp config.example.json config.local.json
python3 wiki_cli.py distill --days 7
```

也可分步执行：

```bash
python3 wiki_cli.py ingest          # 只读增量采集 + 脱敏清洗
python3 wiki_cli.py compile         # 编译 OKF 0.2 Markdown + graph.json + INDEX.md
python3 wiki_cli.py review --days 7 # 生成周度复盘与 300 字个人感悟
python3 wiki_cli.py blog-ideas      # 识别未写博客空白选题 + 生成 3 篇深度大纲
python3 wiki_cli.py pitfalls        # 生成全领域 PR 前避坑清单（可用 --domain 过滤）
python3 wiki_cli.py lint            # 健康巡检：断链 / 孤岛 / 陈旧主题 / 脱敏泄露复核
python3 wiki_cli.py stats           # 查看拓扑与脱敏统计
```

### 2. 毫秒级混合检索、Graph-RAG 问答与 `llms.txt` 导出

```bash
python3 wiki_cli.py search "前后台分离"
python3 wiki_cli.py search "OKF" --type concept
python3 wiki_cli.py ask "Voice Agent 工具调用超时怎样防止重复写入？"
python3 wiki_cli.py llms-txt --out data/llms.txt
```

### 3. 启动交互式 Web 工作台

```bash
python3 wiki_cli.py serve --port 8790
# 浏览器打开 http://127.0.0.1:8790
```

### 4. 可选：启用 LLM 深度增强模式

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
