# 图语料：给 paper-figure 批量找"值得学图的论文"

用户要学一个方向的论文怎么配图（"看看这个领域的图都怎么画""找一批同类论文学配图"），或者 paper-figure 在设计一张图之前需要领域参考时，走这条支线。
它和五个模式共用检索、去重和验证门，但交付物不同：不写综述、不做 Keshav 三遍精读，交付一份带元数据的论文清单和这些论文的开放获取 PDF，
交给 `paper-figure/scripts/corpus.py` 做图层面的分析。0 幻觉铁律照旧：清单里的论文只能来自真实检索结果，并且是 `confirmed`。

## 1. 为什么要放大范围

只找同题论文，学到的是这个小圈子的惯例，也会连带学到它的毛病。同一个图上的问题，别的领域常常已经画得很好：
"一处改动只影响局部"在有些方向里少见好图，在神经科学的病灶实验和材料的局部掺杂里很常见。所以按四个圈检索，每篇记下来自哪个圈（`ring`）：

| 圈 | 找什么 | 怎么检索 | 学什么 |
|---|---|---|---|
| 同题 | 同任务、同基准、直接竞品 | 模式①的最近邻检索；种子论文的前后向引用 | 审稿人熟悉的骨架、必须体现的差异、量级 |
| 同机制 | 同一类机制用在别的任务上（如门控、键值记忆、路由、低秩更新） | 机制名 + 不同任务名；OpenAlex concept 过滤放宽到相邻学科 | 这类机制通常怎么画、哪些部件可以省 |
| 同图职责 | 图要完成同一件事，不论领域（局部干预前后、权衡前沿、误差分类、随规模变化、机制特写） | 结果类型短语（"trade-off frontier""before and after""failure taxonomy""ablation map"）+ 学科不限；Nature / Science 系列、HCI、可视化会议 | 关系怎么编码、主次怎么分、图注怎么配合 |
| 标杆 | 目标会议近三年的最佳论文、oral、高被引；作者指定的范文 | 会议官网奖项页、OpenAlex `cited_by` 降序 + venue 过滤 | 这个会议的读者预期和版面惯例 |

配额是默认值，按目的调：40–80 篇，同题约 30%、同机制 25%、同图职责 25%、标杆 20%；至少三个会议或期刊，年份覆盖近五年，
不只挑视觉上相似的。只学设计时可以只取后两圈；只做审稿对照时只取同题。

和综述选文的差别：这里按"对学图有没有用"选，不按引用中心度排；没有开放获取全文的论文学不了图，放进清单但标 `oa: false`，不计入配额。

## 2. 流程

1. 圈定：和用户确认要学的是哪类图（方法图、Teaser、结果图，还是整篇的配图编排），以及目标会议。用户只说"学配图"时默认整篇编排。
2. 检索：按上表四个圈各写检索式，记进 `search_log.json`（来源、检索式、日期、命中数），候选只来自工具返回。
3. 去重和验证：`dedup.py` → `verify_citations.py`，只留 `confirmed`。
4. 写清单 `figcorpus/figcorpus.json`（列表，每篇一个对象）：
   ```json
   [{"slug": "Meng2022Locating", "title": "...", "year": 2022, "venue": "NeurIPS",
     "arxiv": "2202.05262", "doi": "", "ring": "同题", "tier": "oral"}]
   ```
   `slug` 同时是 PDF 文件名和 corpus.py 里的论文 id；`ring`、`tier`、`venue`、`year` 会进入画像的分层统计。
5. 取 PDF（只取开放获取，只在本地分析，不再分发）：
   ```bash
   python scripts/fetch_fulltext.py --in figcorpus/figcorpus.json --keep-pdf figcorpus/pdfs --pdf-only > figcorpus/fetch.json
   ```
   `fetch.json` 记下每篇的来源 URL 和失败原因；失败的论文如实留在清单里，不换别的论文顶替。
6. 交给 paper-figure：
   ```bash
   PF="<paper-figure 技能目录>/scripts"   # 换成实际安装路径
   python "$PF/corpus.py" build figcorpus/pdfs --out figcorpus --meta figcorpus/figcorpus.json --crops
   python "$PF/corpus.py" profile figcorpus/figures.jsonl
   ```
   之后的编码、精读和把结论变成设计约束，按 paper-figure 的 `references/reference-study.md` 第 6 节做。

## 3. 交付

向用户报告：四个圈各检索到、验证通过、取到 PDF 的篇数；没取到全文的篇目和原因；`figcorpus/profile.md` 的路径。
图语料不是调研报告，不跑 `check_outputs.py` 的精读深度门；但清单本身仍只含 `confirmed` 论文，`search_log.json` 仍要完整。

PDF 和裁切图只用于本地学习，不放进公开仓库、不发给外部服务；学的是抽象做法（角色、编排、比例、图文分工），不复制别人的图。
