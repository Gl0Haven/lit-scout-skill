# lit-scout

学术调研侦察 skill：把"一堆搜索结果"变成**可直接筛选、细读和写作定位**的结构化产物，包括逐篇总结、Keshav 三遍式详读、SOTA/能力对照、gap、baseline、必引清单与集合内引用图。只有拿到原文 evidence 的关系才会升级为方法谱系。

核心承诺：**正式书目不接收未经验证的引用**。论文、DOI、作者只能来自检索工具真实返回；每条引用经多源检索命中真实 DOI/arXiv 并完成元数据比对后才进入 confirmed，灰区保留给人工或原文裁决。`confirmed` 证明论文身份真实，不等于论文结论、指标或质量已经自动核实；后者必须依赖全文 evidence、locator 与 Trust 层。

## 安装
把仓库克隆到所用工具的技能目录，并保持目录名为 `lit-scout`：

| 工具 | 技能目录 |
|---|---|
| Claude Code | `~/.claude/skills/lit-scout` |
| Codex | `~/.agents/skills/lit-scout`（已装在 `~/.codex/skills/` 的可以不动） |
| Antigravity | `~/.gemini/config/skills/lit-scout` |
| 只给单个项目用（Codex、Antigravity） | `<项目根>/.agents/skills/lit-scout` |

以 Codex 为例，从本仓库的 **Code → HTTPS** 复制克隆地址，按提示粘贴。其他工具换掉目标路径：

```powershell
$repo = Read-Host 'Repository HTTPS URL'
git clone -- "$repo" "$HOME\.agents\skills\lit-scout"
```

## 五种模式
| 模式 | 用途 | 详细 |
|---|---|---|
| ① 论文定位 | 给你的工作找 baseline / related work / gap | `references/positioning.md` |
| ② 主题地形图 | 梳理领域流派、SOTA、集合内引用图(有原文 evidence 才升级为方法谱系) | `references/landscape.md` |
| ③ 持续追踪 | 定期追 arXiv/新文，relevance 筛 + digest（`--merge-corpus` 累积不丢历史） | `references/tracking.md` |
| ④ 种子扩展 | 沿一篇论文的前后向引用滚雪球 | `references/seed-expansion.md` |
| ⑤ 稿件引文核验 | 核验现成 .bib/.ris/.tex 引用是否真实/对得上（验证门直接应用，不插引用） | `references/citation-check.md` |

**接需求（进门）**：见 `references/intake.md`。能从话里认出模式就不空问；**用户给模糊领域、没具体方向时，先轻量侦察该领域、把真实子方向摆成带名字+一句话解释的菜单让用户挑、逐级收敛**（兼顾"想广扫整个领域"与"不知道子领域叫啥名"两种），收敛后再路由到模式。

**检索覆盖（不偏科）**：`scout_agent` 两路并取——按时间分段（奠基/里程碑/近期 SOTA）+ 按引用中心度（OpenAlex cited_by 降序抓高被引核心，无论年份）；`completeness_critic` 再查"时间是否畸偏 / 核心文是否齐"。目标是覆盖领域核心，而非只调研老文章或只调研新文章。

## 0 幻觉机制（三档验证门）
`scripts/verify_citations.py` 调 **CrossRef + arXiv + OpenAlex + DBLP + Semantic Scholar** 五源逐条核验，输出：
- **confirmed**：id 解析 + 标题/年份吻合 → 进产物
- **needs-review**：强但不完美（含标题孪生）→ 保留待裁决，**绝不静默删**；可由 `adjudicate_agent` 扒原文按硬字段自动升/降档
- **rejected**：无法解析 / 相似度过低（疑似编造）→ 隔离

交付不变量：**未通过验证门的引用不进入正式书目**，且 review/rejected 候选不会被静默丢弃。

## 快速核验（PowerShell 7）
```powershell
@'
[{"title":"Attention Is All You Need","year":2017}]
'@ | Set-Content -LiteralPath cand.json -Encoding utf8

python scripts/preflight.py
python scripts/verify_citations.py --in cand.json --threshold 0.92 --sleep 0.5 |
  Set-Content -LiteralPath verdict.json -Encoding utf8
```

`verdict.json` 输出 `confirmed`、`review`、`rejected` 三档。完整调研还会由 agent 生成 summaries、taxonomy、SOTA、seeds、search log 等结构化输入，再交给 `build_outputs.py` 统一构建，最后必须通过 `check_outputs.py`。

## 依赖与环境
- Python 3.8+，**核心脚本仅标准库即可运行**；建议 `pip install truststore certifi`（HTTPS 证书，避免精简环境 arXiv 报 CERTIFICATE_VERIFY_FAILED）。
- 部分 Windows 上 `python3` 是商店占位别名 → 用 `python` 或绝对路径。
- **无需任何 API key**（OpenAlex/CrossRef/DBLP/arXiv 免 key；S2 无 key 时限流即跳过）。可选设 `SEMANTIC_SCHOLAR_API_KEY`/`OPENALEX_EMAIL` 提速提配额。
- **OpenAlex API key（可选）**：优先读环境变量 `OPENALEX_API_KEY`，否则读密钥文件（路径由 `OPENALEX_KEY_FILE` 指定，默认 `~/.config/key/openalex_key.txt`，UTF-8 可带 BOM）；都没有则照常免 key 运行。key 只以请求头 `Authorization: Bearer` 发给 `api.openalex.org`，不拼进 URL、重定向不转发、不发给其他主机；报错与日志里一律替换为 `***`。`preflight.py` 只显示"已设/未设"。
- 批量核验/检索前可先 `python scripts/preflight.py` 自检源连通性 + key 状态。
- **PDF 全文抽取（可选）** 另需依赖，装进专用 venv，核心不受影响：`python -m venv .venv && .venv/Scripts/python -m pip install -r requirements-pdf.txt`，用该 venv 的 python 跑 `fetch_fulltext.py`；未装则自动回退摘要。

## 产物
默认把一次调研保存为一个项目目录 `lit-scout-out/<project>/`：

- `report.md`：第一层阅读。每篇提供 220-600 个中文字符、可独立理解的精炼总结，覆盖问题、方法、主要结果与边界，并给出核心要点和深读价值。
- `papers/_index.md`、`papers/<slug>.md`：第二层阅读。逐篇保存 Keshav 三遍式总结、主张证据、图表审读和 Reviewer 复核，并与总览双向链接。
- `obsidian/`：完整 Obsidian 笔记和集合内引用图；有原文 evidence 时才输出方法关系。
- `verified.bib`、`verified.ris`、`verified.csl.json`、`verified.enw`：仅导出 confirmed，并保留真实 DOI 与已核验代码链接。
- `project.json`、`corpus.json`、`needs-review.md`、`rejected.md`：项目入口、canonical 数据与验证审计记录。
- `search-strategy.md`、`survey-draft.md`：分别在提供 search log 或请求投稿体综述时生成。

正式 confirmed 论文至少完成第二遍阅读；必读种子、当前 SOTA、直接竞品等核心论文应完成第三遍。全文不可得等例外必须写明原因和检索审计，不允许用空模板伪装完成。完整契约见 `references/paper-reading.md`。

## 目录
```
lit-scout/
├── SKILL.md                 # 模式路由 + 0幻觉铁律 + 共享底座
├── scripts/
│   ├── verify_citations.py  # 确定性多源验证门 (三档 + 持久缓存 + 跨索引三角验证 + 可选API-key)
│   ├── verification_cache.py# SQLite 验证缓存 (跨运行只验一次, TTL 90 天)
│   ├── dedup.py             # 候选去重 (DOI主键 + 标题作者兜底 + 预印本↔出版归并)
│   ├── parse_refs.py        # 模式⑤: .bib/.ris/.tex/.txt 参考文献 → 候选 JSON
│   ├── preflight.py         # 批量前连通性自检 (源可达性 + key 状态)
│   ├── fetch_fulltext.py    # 抓开放获取 PDF 抽全文 markdown (PyMuPDF, 需 PDF venv)
│   ├── check_claims.py      # claim 层证据定位 (SOTA 数字/关系断言, 配 faithfulness_agent)
│   ├── build_outputs.py     # 单一 canonical 数据流导出 (verdict → corpus → bib/ris/csl/enw/report/obsidian) + trust层
│   ├── check_outputs.py     # 输出一致性校验门 (交付前必跑, 支持 --mode)
│   └── check_voice.py       # 去 AI 味扫描(WARN) + survey 引用硬校验(\cite{}/[citekey])
├── references/              # 各模式流程 + 检索源 + 输出/OS 规则
│   └── paper-reading.md      # 两层总结 + Keshav 三遍阅读深度契约
├── agents/                  # 各 agent prompt（按模式调度）
├── assets/                  # watchlist 等模板
├── evals/
│   ├── trigger-eval.json    # 触发评测集
│   ├── gold-citations.json  # 验证门回归 gold set (已知真/假引用)
│   ├── run_gold.py          # 跑 gold set, 报混淆矩阵 + 校验 0幻觉不变量
│   ├── fixtures/            # 总结/全文来源的离线 E2E fixtures
│   ├── test_fetch_fulltext.py # fetch_fulltext 离线单测(mock 网络: resolver 分支 + %PDF 守卫 + 抽取)
│   └── test_summary_pipeline.py # summaries v2 归一化、渲染、schema 与离线 E2E 回归
├── requirements.txt         # 可选 truststore/certifi (HTTPS 证书)
├── requirements-pdf.txt     # 可选 PDF 全文抽取 (PyMuPDF/pymupdf4llm/pdfplumber, 装进 .venv)
└── LICENSE                  # MIT
```

可信度层(Trust)：confirmed 只代表"真实存在"，build_outputs 另算 **撤稿/评审层(preprint/report/conference/journal)/引用热度/版本状态/期刊质量软信号**，并结合验证门的**跨索引三角验证**，report 出「可信度告警」(撤稿禁作 baseline、纯预印本、单索引存疑、venue 元数据稀薄)。人工类型覆盖后会同步派生 Trust 标签；**存在性 ≠ 可信度**。

全文与 claim 核对(可选，0 幻觉脊柱的深化)：`fetch_fulltext.py` 抓开放获取 PDF 抽全文 → `check_claims.py` 在全文里机械定位 SOTA 指标值/关系断言的证据 → `faithfulness_agent` 判定并撤下不被支持的论断。把"引用存在"推进到"论断也对得上"。需 PDF venv（`requirements-pdf.txt`），抓不到自动回退摘要。

输出人设(去 AI 味)：报告散文走"同领域资深同门"人设（与进门 `intake.md` 同一人设），两种语域——**笔记体**(默认 report.md，给自己看)与**投稿体**(可选 `survey-draft.md`，能直接进综述/论文，只引 verified.bib)。规范见 `references/voice.md`；`check_voice.py` 扫 AI 套话(WARN) + 硬校验 survey 行内引用(`\cite{}` 或 `[citekey]`，跳过代码块内的格式说明)必须命中 verified.bib。

## 端到端数据流（杜绝漂移）
```
(可选先 preflight.py 自检源连通性)
candidates → dedup.py(去重: DOI主键+标题作者兜底+预印本↔出版归并)
          → verify_citations.py(五源核验 + 持久缓存 + 跨索引三角验证) → verdict.json(confirmed/review/rejected)
  可选深度: fetch_fulltext.py(抓OA全文) → check_claims.py(claim证据定位) → faithfulness_agent 撤下不实断言
  agent 产出可选输入: summaries(v2 项目总述 + 三遍式详读) · code_repos · taxonomy · sota · seeds · manual_overrides
                      · search_log(来源/平台/检索式/去重/筛选文献流) · positioning(模式①) · circles(模式④)
          → build_outputs.py [--summaries --code-repos --taxonomy --sota --seeds --overrides
                              --search-log --positioning --circles --merge-corpus]
              → project.json + corpus.json(canonical, 含 trust 可信度层)
                → report.md(逐篇精炼总述) / papers/_index.md / papers/<slug>.md(Keshav 详读)
                  / verified.bib / verified.ris / verified.csl.json / verified.enw
                  / obsidian/ / needs-review.md / rejected.md
                  / search-strategy.md(可选) ; survey_writer_agent 另出 survey-draft.md(可选)
          → check_outputs.py [--mode landscape|positioning|seed|tracking] (正式调研拒绝旧版单段摘要；必须 ALL PASS 才交付)
          → check_voice.py (去 AI 味 WARN + survey 引用硬校验; check_outputs 末尾自动调)
```
身份(id/title/year)以 verdict 为权威，富化只补不覆盖；引用边诚实标 `cites`（方法谱系须每边带原文 evidence）；`--overrides` 不伪造源 type，但会同步人工校正后的导出类型与派生 Trust 标签。

## 测试与回归
先跑全部离线回归：

```powershell
python -m unittest discover -s evals -p "test_*.py"
```

分层检查包括：
- **验证门 0 幻觉不变量**（需网络）：`python evals/run_gold.py --no-cache --sleep 2`。跑 28 条已知真/假引用 gold set，
  报混淆矩阵并断言「0 编造进 confirmed、0 真论文被 rejected」，违反即非 0 退出。
- **全文抽取逻辑**（离线，秒级）：`python evals/test_fetch_fulltext.py`。mock 网络，覆盖 `fetch_fulltext`
  的 resolver 各分支（pdf_url 优先 / oa_url 兜底 / 真无 OA / 查询失败区分）+ `%PDF` 魔数守卫 + 真实抽取（用 fitz 现造 PDF）。
  未装 PDF 库时抽取那条自动 SKIP，其余仍跑。
- **双层总结管道**（离线，秒级）：`python evals/test_summary_pipeline.py`。覆盖旧摘要兼容、`overview` 质量、项目清单、逐篇 Keshav 详读、双向链接、schema 失败路径及 `build_outputs → check_outputs` 端到端。
- **触发评测**：`evals/trigger-eval.json`（25 条，含模糊领域/稿件核验等正反例），核对 skill 描述的触发准确度。

## License
MIT，见 [LICENSE](LICENSE)。
