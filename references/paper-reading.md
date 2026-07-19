# 论文阅读与长总结规范

本规范把 S. Keshav 的三遍阅读法落到 lit-scout 的可验证数据结构。目的不是让每篇总结都变长，而是让阅读成本随论文价值递增，并让“作者说了什么、证据在哪、我们如何判断”彼此分开。

## 方法依据

Keshav, *How to Read a Paper*, ACM SIGCOMM Computer Communication Review 37(3), 2007, DOI `10.1145/1273445.1273458`：

- 第一遍约 5-10 分钟，浏览题名、摘要、引言、章节标题、结论和参考文献，以 5Cs 判断论文类别、上下文、正确性、贡献和清晰度。
- 第二遍细读方法和证据，暂时跳过难证明；特别检查图表、坐标轴、误差线和未读参考文献，并能用证据概括论文主线。
- 第三遍尝试“虚拟重做”研究，挑战假设和设计，识别创新、缺陷、遗漏引用及未来工作。

原文：[University of Waterloo 课程镜像 PDF](https://cs.uwaterloo.ca/~brecht/courses/854-Experimental-Performance-Evaluation-2018/readings/keshav-paper-reading.pdf)；书目信息：[ACM DOI](https://doi.org/10.1145/1273445.1273458)。

用户提供的“先筛选、再 Figure-first、最后 Reviewer 阅读”适合作为实证论文的具体化：图表常承载主要实验链，但不能推广成“任何论文都 Figure 比正文重要”。理论论文的证据可能在定义与证明，系统论文还要审工作负载和评测公平性，综述论文则要审检索范围和纳排标准。

复现状态借鉴 ACM 对 artifact available、artifact evaluated、results validated 的区分，但这里只作为内部审读标签，不冒充 ACM 官方 badge。参考：[ACM Artifact Review and Badging](https://www.acm.org/publications/policies/artifact-review-and-badging-current)。2025 年预印本 CLAIM-BENCH 也提示长文中的 claim-evidence 对齐仍是模型弱项，分阶段逐条核对有帮助但成本更高；它仍在评审中，只作补充动机，不作强规范依据：[arXiv:2506.08235](https://arxiv.org/abs/2506.08235)。

## 深度选择

| 深度 | 允许的来源 | 适用情形 | 目标正文量 |
|---|---|---|---|
| `pass1` | `metadata+secondary` / `abstract` / `abstract+figures` / `fulltext` / `fulltext+artifacts` | 候选初筛与淘汰；正式集合仅在原文不可得且有例外记录时允许停留 | 180-350 中文字符 |
| `pass2` | `abstract+figures` / `fulltext` / `fulltext+artifacts` | 所有正式 `confirmed` 论文的最低交付深度 | 600-1200 中文字符 |
| `pass3` | `fulltext` / `fulltext+artifacts` | 核心圈、必读、当前 SOTA、直接竞品，以及需要批判审读或复现决策的论文 | 1000-2000 中文字符 |

字数是信息密度目标，不是硬性上限。检查器只对低于 `180/600/1000` 的生成正文报 WARN；原文证据、URL、定位符不计入正文量，防止复制长引文来“达标”。来源不足时应降低 `read_depth`，而不是补写常识。

### 正式交付门槛

- 候选检索结果先做 `pass1`；被排除或仅待复核的候选可以停在第一遍。
- `landscape`、`positioning`、`seed` 的正式 `confirmed` 集合逐篇至少 `pass2`。
- 核心圈、`必读`、`当前SOTA`、`直接竞品`，以及 SOTA/定位输入中承担核心比较角色的论文必须 `pass3`。
- 原文确实不可得时允许低于目标深度，但必须填写机器可审计的 `depth_exception`。它是证据缺口声明，不是“内容较少”或“时间不够”的免责项；一旦取得全文，应删除例外并补足目标遍次。

## 项目级双层阅读

一次 `--out` 对应一个调研项目。输出不是把同一份长总结复制到各处，而是分成两个阅读层级：

1. `report.md` 用于先理解、再筛选。每篇的 `overview.summary` 必须在脱离其余字段时仍能说清研究问题、核心方法、主要结果和证据/适用边界；目标 220-600 中文字符。另列 1-3 个核心要点和 `read_for`，说明继续阅读能获得什么。它不能只是标题改写、泛泛评价或一句 TL;DR。
2. `papers/<slug>.md` 用于单篇深读。每篇固定显示 Keshav 第一、二、三遍的完整骨架；实际完成的遍次渲染分析内容，尚未进入的遍次明确标记“状态: 未进入”并说明原因，不能用摘要或推测补齐。笔记同时保留来源、证据定位、引用关系与代码信息。`papers/_index.md` 汇总入口，逐篇笔记与 `report.md` 互相链接。

`overview` 是展示层，不替代证据层。所有数字、比较和结论仍须能回到 `pass1/pass2/pass3` 的可见材料与定位；若只能读到摘要，就在总述里明确该边界。旧 summaries v2 缺 `overview` 时，构建器可从 `gist`、`method`、第一条主张和第一项局限保守合成，但校验器会 WARN，后续新提取应原生生成。

## summaries v2 schema

`summaries.json` 顶层仍是 `{slug: record}`。新记录格式如下；`pass2`、`pass3` 只在对应阅读深度出现：

```json
{
  "schema_version": 2,
  "read_depth": "pass1|pass2|pass3",
  "source_scope": "metadata+secondary|abstract|abstract+figures|fulltext|fulltext+artifacts",
  "source_url_or_id": "DOI/arXiv/PDF URL/稳定来源标识",
  "depth_exception": {
    "required_depth": "pass2|pass3",
    "code": "fulltext_unavailable|retrieval_failed|access_restricted|source_incomplete",
    "reason": "未达到目标深度的具体材料缺口",
    "attempted_sources": ["出版社落地页", "作者主页", "机构仓储"],
    "last_attempted": "YYYY-MM-DD"
  },
  "overview": {
    "summary": "220-600 中文字符；独立交代问题、方法、主要结果和证据或适用边界",
    "key_points": ["最重要的机制或贡献", "最重要的结果或限制；共 1-3 项"],
    "read_for": "为什么值得进入单篇详读，或详读时应重点解决什么问题"
  },
  "pass1": {
    "category": "论文类别与研究范式",
    "context": "解决什么问题，位于哪条工作线上",
    "correctness": "第一遍可检查到的前提、论证完整性与风险；不能代替正式复核",
    "contributions": ["贡献一", "贡献二"],
    "clarity": "表达、定义、图表是否足以继续阅读",
    "gist": "核心问题、方法、主要结果和适用边界",
    "importance": "为什么值得或不值得继续投入时间",
    "relevance": "与当前课题的具体关系；未知时说明缺什么信息",
    "decision": "stop|pass2|pass3",
    "reason": "阅读决策依据"
  },
  "pass2": {
    "method": "输入、关键步骤、输出、训练/推理或实验链",
    "claims": [
      {"claim": "作者主张", "evidence": "短原文证据", "locator": "Abstract/Section 4/Table 2"}
    ],
    "figure_status": "reviewed|not_available|not_applicable|not_assessed",
    "figures": [
      {
        "locator": "Figure 2",
        "experiment": "做了什么",
        "control": "对照/baseline；原文未给则明确写未报告",
        "finding": "图表实际显示什么",
        "assessment": "supports|partial|unclear|contradicts",
        "evidence": "caption/正文中的短证据"
      }
    ],
    "limitations": {
      "status": "reported|inferred|none_found|not_assessed",
      "items": [
        {
          "text": "局限",
          "basis": "author_stated|analyst_inferred",
          "evidence": "支持该判断的短证据",
          "locator": "Section 6/Page 9"
        }
      ]
    },
    "questions": ["读完第二遍仍未解决的问题"]
  },
  "pass3": {
    "assumptions": [
      {
        "text": "关键假设",
        "basis": "explicit|implicit|analyst_inferred",
        "evidence": "原文或设计事实",
        "locator": "Section 3.1"
      }
    ],
    "reviewer_questions": ["针对设计、统计、混杂、外推或比较公平性的具体问题"],
    "reproduction": {
      "status": "not_assessed|artifact_available|artifact_evaluated|reproduced|replicated",
      "evidence": "仓库、文档、运行记录或复现实验；not_assessed 可留空"
    },
    "next_steps": ["由现有限制直接导出的下一步研究或验证"]
  },
  "positioning": {
    "role": "奠基/里程碑/方法基座/当前SOTA/直接竞品/最新近邻/必读/背景",
    "reason": "为什么承担该角色，不能只复述标签"
  },
  "external_context": [
    {"text": "论文之外的语境", "source": "外部来源", "evidence": "短证据"}
  ]
}
```

## 字段语义与证据边界

- `source_scope` 描述实际读到的材料，不描述理想状态。只看摘要不得写 `fulltext`；只看到论文落地页也不能当全文。原文不可得、仅凭书目信息与可靠二手材料做历史定位时使用 `metadata+secondary`，并把二手事实放入 `external_context`，不得据此生成第二遍或第三遍判断。
- `depth_exception` 只在当前 `read_depth` 低于正式目标且原文不可得时出现。`required_depth` 写应达到的目标，`reason` 说明缺什么，`attempted_sources` 记录实际尝试，`last_attempted` 使缺口可复查；已有 `fulltext/fulltext+artifacts` 时使用例外属于数据矛盾。
- `overview.summary` 是面向项目总览的自足叙述，不是 `gist` 的机械扩写。220-600 字是可读性目标：短于 220 字通常不足以同时交代问题、方法、结果和边界，长于 600 字则应把证据细节移到逐篇笔记。`key_points` 必须有 1-3 个非空条目，`read_for` 必须具体。
- `gist` 要同时覆盖问题、方法、主要结果和边界。只写“提出一种新方法并取得更好效果”不合格。
- `pass1.decision` 记录第一遍之后的真实去向。已完成第二遍时不能仍写 `stop`；已完成第三遍时必须写 `pass3`，避免阅读深度与决策互相矛盾。
- `correctness` 在第一遍只是初筛：检查结论是否明显超出摘要/图表、比较是否缺关键条件、是否存在撤稿等风险。没有足够材料时写“仅摘要级，无法判断统计与实现正确性”，不能写“正确”。
- `claims` 每条只放一个可核主张。`evidence` 保持短小，`locator` 必须可回查；不要把整段摘要复制成一条证据。
- `limitations.status=none_found` 只表示已在可见材料中主动查找但未发现作者陈述，绝不等于没有局限；没查就是 `not_assessed`。这两种状态的 `items` 必须为空，只有 `reported/inferred` 才填写局限条目。
- 分析者推断的局限和假设必须引用观察到的设计事实，并明确标 `analyst_inferred`，不得伪装成作者自述。
- `external_context` 与论文原文结论分区渲染。引用其他论文、社区复现、用户经验或政策背景时必须放这里；其文字不计入摘要正文最低字数。

## 第二遍的学科化审读

**实证/生命科学**：按 Figure 顺序重建实验链，逐项看实验问题、处理组/对照组、样本与重复、统计方法、误差线、效应量、是否支持结论。Figure-first 是导航方式，不是跳过 Methods 和统计细节的理由。

**理论/算法**：重建定义、问题设定、关键命题、证明骨架、复杂度和成立条件。图表可 `not_applicable`，但 `claims` 应定位到 theorem/lemma/equation/section；第三遍重点找隐藏假设、边界情况和反例。

**系统/安全**：检查 threat/system model、硬件与软件环境、工作负载、baseline 版本和调参、公平性、吞吐/延迟/能耗、方差、消融及失败场景。单次演示或 cherry-picked case 不能替代系统评测。

**综述/系统评价**：检查数据库、检索式、时间窗、纳排标准、去重、质量评价和 taxonomy 构造。没有原始实验时，Figure 审读应转为流程图、证据表和覆盖面审读，不虚构对照组。

## 第三遍与复现状态

- `artifact_available`：找到了可访问产物，只证明“有”。
- `artifact_evaluated`：已检查文档、完整性和基本可运行性；必须给检查证据。
- `reproduced`：使用作者产物/流程得到与论文一致的主要结果。
- `replicated`：独立实现或独立产物得到一致结论。
- `not_assessed`：没有做产物检查或复现实验。仅看到 GitHub 链接仍最多是 `artifact_available`。

第三遍不是泛泛“挑刺”。每个 Reviewer 问题应指出会影响哪条结论、缺少哪项对照或证据；`next_steps` 应从已识别的假设或局限直接导出。

## 长而不水的写法

1. 第一段交代问题、方法、主要发现和适用边界；不要用领域背景凑篇幅。
2. 第二遍的新增字数主要来自方法链、主张-证据对、图表判断和局限，不是把 `gist` 换词复述。
3. 第三遍的新增字数主要来自假设、Reviewer 问题、复现证据和下一步实验，不写空泛“未来可进一步研究”。
4. 重要论文允许明显更长；低相关候选可在第一遍淘汰，但进入正式 `confirmed` 集合后仍须满足交付门槛或给出有效例外。篇篇等长本身就是质量问题。
5. 证据不足的字段直接写边界；未知信息不会因文字更长而变成已知事实。
