# 输出格式、数据流与 OS 规则

## 单一 canonical 数据流
```
verdict.json(验证门三档) ──┐
summaries(v2)/code_repos/taxonomy/sota/seeds/manual_overrides.json(agent 产出, 均可选) ──┤
                          ▼
              build_outputs.py  → project.json + corpus.json(canonical 唯一真相)
                          ▼ 全部由 corpus 派生, 杜绝漂移
   report.md · papers/(_index.md + <slug>.md) · verified.bib · verified.ris
   obsidian/(*.md + _MOC.md) · needs-review.md · rejected.md
                          ▼
              check_outputs.py [--mode landscape]  必须 ALL PASS 才交付
```
身份(id/title/year)取自 verdict；富化只补不覆盖。`manual_overrides.json` 按 **slug→doi→arxiv→id** 命中，`bibtype` 不改源 `work_type`，但会同步派生的 Trust 类型，避免导出与报告口径冲突。

## OS 针对性输出（必守）
| 项 | Windows | macOS/Linux |
|---|---|---|
| 编码 | **强制 UTF-8（无 BOM）**，绝不依赖 cp936/GBK 默认 | UTF-8 |
| 脚本 stdout | `sys.stdout.reconfigure(encoding="utf-8")`（脚本已做） | 默认即可 |
| 解释器 | 用 `python`（部分 Windows 上 `python3` 是商店占位别名，静默失效） | `python3` 通常可用 |
| 路径 | 绝对 Windows 路径或 `$HOME`，勿硬编码 POSIX 路径 | - |

## 产物清单
| 文件 | 内容 |
|---|---|
| `project.json` | 项目级稳定入口：项目名、目录名、论文数、schema 版本，以及 `report.md`、`papers/_index.md`、`papers/`、`obsidian/_MOC.md` 的相对路径 |
| `corpus.json` | canonical 记录 + citation_edges + taxonomy/sota/seeds/search_log；每篇含 canonical `paper_summary`，顶层标 `summary_schema_version: 2`；另含 enrich_match_score/enrichment_errors/code_meta/override_meta |
| `report.md` | 第一层阅读：At a glance + 必读种子 + Taxonomy + SOTA + 阅读覆盖与证据缺口 + 每篇可独立理解的精炼总结、核心要点、深读价值、阅读状态和边界 + 逐篇详读链接 + 其余审计章节 |
| `papers/_index.md` | 第二层阅读入口：按种子角色与阅读深度排列全部 confirmed 论文，链接到每篇详细总结 |
| `papers/<slug>.md` | 单篇完整 Keshav 三遍式总结 + 来源证据 + 引用关系 + 代码信息；顶部返回 `report.md` 与逐篇索引 |
| `verified.bib` / `verified.ris` | **仅 confirmed**；Zotero/EndNote 导入；citekey ASCII、作者 ` and ` 分隔、含 AB 摘要(.ris)与 code note |
| `obsidian/<slug>.md` | 与逐篇详读同源的 Obsidian 完整笔记 + `cites::`/`cited-by::` 引用图 + 代码段(带 source/official)，用于既有知识库兼容 |
| `obsidian/_MOC.md` | 研究地图：有 taxonomy 则按流派分组，`[[slug|短标题]] — 完整title`(不截断) |
| `needs-review.md` / `rejected.md` | 三档落档，空档也生成"无…条目" |
| `survey-draft.md`（可选） | survey_writer_agent 产出的投稿体 Related Work/综述草稿；行内 `\cite{citekey}` 只引 verified.bib；交付前 check_voice 硬校验每个 \cite 解析 |

## report.md 结构（At a glance + 卡片式）
- 头部一行 `> **At a glance** — N confirmed · M review · K rejected · X code · Y edges · Z 流派`
- **必读种子**(seeds, 带 role) → **Taxonomy**(方法重聚类) → **SOTA/能力对照**(定量指标表 + 定性能力证据表) → **阅读覆盖与证据缺口**(pass1/2/3 计数、pass3 目标、降深度例外) → **论文总览卡片**(▸slug—完整title / 元数据 / 220-600 字精炼总结 / 1-3 个核心要点 / 深读价值 / 阅读状态 / 第一项边界 / `papers/<slug>.md` 链接 / 代码 / DOI) → **集合内引用图**(cites) → **代码可得性** → **富化告警**(人话化) → **人工覆盖记录** → **完整标题对照**
- `report.md` 不重复主张证据表、逐图审读和 Reviewer 问题；这些内容只在 `papers/<slug>.md` 与兼容的 `obsidian/<slug>.md` 展开。
- 缺 taxonomy/sota/seeds 输入 → 明示"未提供 X 输入"，**不降级成裸清单**。

## bibtype 选择
- 优先 `manual_overrides` 的 `bibtype`(人工元数据/导出修正)；否则读源 work_type；冲突时 venue 性质校正(Proceedings/Symposium/Conference/Workshop→inproceedings；Transactions/Journal→article)；都缺才 `@misc`。
- override 的 bibtype 不写回 `work_type`，corpus 里保留"源 type"与"导出修正"之分；派生 `trust.venue_type/peer_reviewed` 必须跟随已校正类型（如 `techreport → report/None`）。

## 缺字段跨源兜底
- venue/year/authors/摘要 在主源缺 → 换源补(OpenAlex↔CrossRef↔DBLP↔arXiv)；仍无则留空/标注，**不占位猜测**。
- 标题检索兜底有相似度门(ENRICH_MATCH_MIN)，低分不采信、记 `enrichment_errors`，报告"富化告警"人话化呈现。

## 输入文件 schema（agent 产出，均可选）
- `summaries.json` 使用 `summaries v2`：`{slug:{schema_version:2, read_depth, source_scope, source_url_or_id, depth_exception?, overview:{summary,key_points,read_for}, pass1, pass2?, pass3?, positioning, external_context?}}`。`overview.summary` 为 220-600 中文字符的自足总述，`key_points` 必须有 1-3 项，`read_for` 说明进入单篇详读能解决什么问题。正式 confirmed 至少 `pass2`，核心/必读/当前 SOTA/直接竞品须 `pass3`；原文不可得时才允许以 `depth_exception:{required_depth,code,reason,attempted_sources,last_attempted}` 降级。完整字段、深度门槛和证据语义见 `references/paper-reading.md`。旧 v2 缺 `overview` 时可兼容合成并 WARN；旧版 `{summary, source_type, ...}` 仍可读取，但新产出不得继续使用旧格式。
- `code_repos.json` `{doi|arxiv|title-key:{url, source, official, stars, evidence}}`（无则全 none-found，不内置样例）
- `taxonomy.json` `[{family, idea, members:[slug], evidence}]`（方法重聚类，members 须 confirmed slug）
- `sota.json` `[{slug, method, dataset, metric, value, kind:"quantitative"|"qualitative", evidence, source, locator?}]`。`slug` 必须是 confirmed；`evidence` 与 `source` 都必填，不能二选一。`quantitative` 还必须给出真实数值和 `locator`（Abstract/Section/Table/Figure），占位符或“better”等定性词不能进入定量表；`qualitative` 只陈述原文支持的能力，不伪造统一指标。
- `seeds.json` `[{slug, role}]`（slug 必须是 confirmed；role 推荐 奠基/里程碑/方法基座/当前SOTA/直接竞品/最新近邻/必读，扩展角色只 WARN）
- `manual_overrides.json` `{slug|doi|arxiv|id:{bibtype?, venue?, year?, work_type?, reason}}`
- `positioning.json`（模式①）`{contribution, neighbors:[{slug,diff,evidence}], gap, baselines:[{slug,why,metric}], must_cite:[{slug,role}], related_work_skeleton}`；slug 须 confirmed，diff/baseline 须可追到原文。
- `circles.json`（模式④）`{seed:{slug,title}, core/adjacent/peripheral:[{slug,relation,evidence,cited_by}]}`；中心度只记 API 真实被引，关系须带 evidence。
- `search_log.json` 用于复现检索与筛选过程，而不是给报告补一句“检索过”。最小可靠结构：
  ```json
  {
    "date": "YYYY-MM-DD",
    "databases": [{"name": "OpenAlex", "platform": "OpenAlex API", "url": "..."}],
    "queries": [{"db": "OpenAlex", "platform": "OpenAlex API", "cluster": "概念簇", "string": "完整检索式", "hits": 0, "date": "YYYY-MM-DD"}],
    "inclusion": ["纳入标准"],
    "exclusion": ["排除标准"],
    "deduplication": {"method": "DOI 优先，标题/作者/年份回退", "software": "脚本及版本"},
    "counts": {"found": 0, "after_dedup": 0, "screened": 0, "records_excluded": 0, "fulltext_sought": 0, "not_retrieved": 0, "fulltext_assessed": 0, "reports_excluded": 0, "included": 0},
    "exclusion_reasons": [{"reason": "不符合主题", "count": 0}],
    "supplementary_searches": [{"method": "backward citation chasing", "source": "起点论文", "date": "YYYY-MM-DD", "results": 0}]
  }
  ```
  `build_outputs.py` 据此生成 `search-strategy.md`，将题录筛选、全文获取、全文资格评估与 lit-scout 的 confirmed/review/rejected 存在性验证门分开报告。输入一旦提供，checker 会强校验必填字段、非负计数、`screened = records_excluded + fulltext_sought`、`fulltext_sought = not_retrieved + fulltext_assessed` 及 `included = confirmed`；缺来源平台、全文排除原因合计不一致等质量缺口记 WARN。字段设计参考 [PRISMA 2020](https://www.prisma-statement.org/prisma-2020) 与 [PRISMA-S](https://systematicreviewsjournal.biomedcentral.com/articles/10.1186/s13643-020-01542-z)，但 lit-scout 的普通 landscape 产物不因此自称系统综述。

## Trust 可信度层（build_outputs 自动算，存在性之外）
每篇 corpus 记录带 `trust: {is_retracted, venue_type, peer_reviewed, citation_velocity, version_status}`：
- `venue_type` ∈ preprint/report/workshop/conference/journal/unknown（OpenAlex source.type 优先，venue 串兜底；人工 `techreport` 覆盖优先；dedup 的 `version_status` 表明有正式版时不冤判为 preprint）。
- report 出「可信度告警」：撤稿（禁作 baseline）+ 纯预印本（未评审）；`.bib` 给撤稿条目加 `RETRACTED` note；Obsidian frontmatter 带 `venue_type/peer_reviewed/retracted`（Dataview 可查）。
- check_outputs：撤稿必须在报告显式告警，trust 字段须齐备，人工技术报告覆盖与 trust 分类必须一致。
