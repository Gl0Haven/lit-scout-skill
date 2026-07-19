# 可选导出：Zotero / Obsidian（非强需）

仅当用户明确要求外部导入时使用本节。核心产物是项目目录 `lit-scout-out/<project>/`：`report.md` 负责逐篇精炼总述，`papers/` 负责完整 Keshav 详读，`verified.bib` 负责书目；Zotero/Obsidian 是在此基础上的导入与兼容层。
**只导出 confirmed 条目；review/rejected 永不进入导出。**

## Zotero（存论文）
- 默认：导出 `verified.bib`(BibTeX) 或 `.ris`，用户拖进 Zotero 导入。零鉴权、最稳。
- 每条带真实 DOI/arXiv，Zotero 自行抓元数据/PDF。
- 进阶（可选，需用户提供 API key + libraryID）：Zotero Web API 程序化建条目。无 Zotero MCP/凭证时不设默认。

## Obsidian（展示引用图；有 evidence 才升级谱系）
为每篇 confirmed 论文生成一个 .md 笔记，用 wikilink 关系让 Graph View 渲染。**关系分两段，默认只输出引用图**（与 `build_outputs.py` 的 `cites::` 输出一致）：

笔记模板（内联，build_outputs.py 即按此生成）：
```markdown
---
title: "<title>"
authors: [...]
year: 2021
venue: <venue>
doi: 10.xxxx/xxxx        # 或 arxiv: 2407.xxxxx
tags: [<方法流派, 由 taxonomy_agent 填>]
---
# <title>

## 论文总结
### 第一遍：筛选与五问
- **核心概括**：<研究问题、方法、主要结果与边界>
- **Category / Context / Correctness / Contributions / Clarity**：<Keshav 五问>
- **与当前课题的关系**：<直接相关/方法相关/背景相关/暂不相关 + 理由>
- **阅读决策**：<跳过/保留/进入第二遍/进入第三遍 + 理由>

### 第二遍：方法、主张与证据（仅 pass2/pass3）
- **方法与设置**：<数据、对照、指标、假设与实现条件>
- **主张**：<作者主张>；**证据**：<结果/图表/推导>；**定位**：<页码/章节/图表>
- **局限与待核问题**：<明确区分作者自述、分析判断和未核查项>

### 第三遍：Reviewer 复核（仅 pass3）
- **关键假设与风险**：<虚拟复现时发现的设计、统计或外推风险>
- **Reviewer 问题 / 下一步**：<可验证问题与后续实验>
- **复现状态**：<未评估/材料不全/可运行/部分复现/完全复现>

## 来源证据
- source_scope:: <abstract|abstract+figures|fulltext|fulltext+artifacts>
- source:: <DOI/arXiv/URL>
- note:: <读取边界；缺少结构化总结时必须明确标为 metadata TL;DR 回退>

## 集合内引用图（默认；relation=cites，证据=referenced_works）
- cites:: [[<被引论文>]]
- cited-by:: [[<施引论文>]]

## 方法谱系（可选；仅当每条边有原文 evidence 才写，否则整段省略）
- improves:: [[<前驱>]]  — 证据: "原文/施引句片段…"
- baseline-of:: [[<...>]]  — 证据: "…"
```
铁律：**无原文 evidence 不得出现 improves::/baseline-of::/extends:: 等谱系标记**（check_outputs.py 会拦）。`uses-dataset::` 等事实关系可来自抽取。
- MOC：扁平索引由 build_outputs 生成；方法 taxonomy 由 taxonomy_agent 重聚类后填，勿用源 auto-topic。
- frontmatter 兼容 Dataview，可查询出 SOTA 表。
- `summaries.json` 应使用带 `overview` 的 `summaries v2`；完整字段、双层阅读、深度门槛和篇幅规则见 `paper-reading.md`。`obsidian/<slug>.md` 与 `papers/<slug>.md` 使用同一份完整总结数据；旧版单行 `summary` 只做兼容展示并标注为 legacy，不冒充结构化深读。

## 铁律
无 evidence 的关系**不写 wikilink**（避免画出臆造的边）。导出前确认每条都在 confirmed 集合内。
