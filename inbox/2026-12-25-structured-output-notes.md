---
title: 工程随笔：LLM 结构化输出容错与确定性 Grounding 备忘
date: 2026-12-25
tags: [LLM, 结构化输出, Grounding, Evals, 容错设计]
domain: ai-agent
type: note
---

# 工程随笔：LLM 结构化输出容错与确定性 Grounding 备忘

## 问题现象

在会议理解、阶段纪要与会后成果生成链路里，哪怕开启了 strict `json_schema`，上游模型网关仍然可能返回 HTTP 200 但正文是无效 JSON、字符串内未转义引号、或者因为输出超长被直接截断。

更隐蔽的问题是：过去试图在 LLM 之后堆叠大量后置正则“语义裁判”或伪置信度门禁，结果把合法的口语化表述误杀掉，维护成本越来越高。

## 关键实践与取舍

1. **协议层优雅降级**：检测到网关忽略 `json_schema` 返回 `invalid_json` 时，自动降级并执行带错误反馈的单次自愈重试；对未转义引号和 Markdown 反斜杠做定向修复，而不是直接整包丢弃。
2. **长度截断拆分与条目级裁剪**：整包超长时按块拆分；单条语义或证据瑕疵采用条目级裁剪与软告警，避免“一粒老鼠屎坏了一锅汤”。
3. **移除后置正则语义裁判，转向确定性 Grounding + 离线 Evals**：与其用脆弱正则去猜模型意图，不如明确引用边界（如 `visualFrameIds`、原话字面约束），再把回归验证交给包含 datasets、graders、judges 和 virtual replayer 的自动化评测体系。

## 值得写成博客的切入点

- 为什么 strict `json_schema` 不是银弹？从一次 200 `invalid_json` 排查讲起。
- 对比“后置正则硬拦”与“确定性 Grounding + 条目级降级 + Evals 闭环”的工程边界。
