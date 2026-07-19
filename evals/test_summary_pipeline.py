#!/usr/bin/env python
"""summaries v2 的离线回归测试：兼容、契约、渲染与端到端导出。"""
import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import build_outputs as bo
import check_outputs as co
import check_voice as cv


def _analysis(prefix):
    return (
        f"{prefix}。作者先界定研究对象与适用条件，再说明数据、比较基线和判定标准；"
        "结论只覆盖已观察的样本与实验设置，不自动外推到未测试场景。"
        "这里同时记录支持结论的证据、仍未排除的替代解释，以及它对当前课题决策的具体影响。"
    )


def make_summary(depth="pass3"):
    scope = {"pass1": "abstract", "pass2": "abstract+figures", "pass3": "fulltext+artifacts"}[depth]
    record = {
        "schema_version": 2,
        "status": "structured",
        "read_depth": depth,
        "source_scope": scope,
        "source_url_or_id": "doi:10.5555/verified.2024",
        "overview": {
            "summary": (
                _analysis("论文针对跨设备识别在新设备上明显退化的问题")
                + _analysis("作者采用设备隔离的数据划分、共享编码器和域约束损失进行验证")
                + "结果表明该方法在已测试设备上优于统一训练基线，但证据尚未覆盖采集环境同步变化的情形。"
            ),
            "key_points": [
                "用设备级留出划分避免同设备样本泄漏，并报告未见设备上的泛化结果。",
                "将域约束损失与统一训练基线置于相同编码器和评估协议下比较。",
            ],
            "read_for": "适合用来设计跨设备实验协议、选择比较基线，并识别设备偏移与环境偏移尚未分离的证据边界。",
        },
        "pass1": {
            "category": _analysis("这是一项有对照实验的系统研究"),
            "context": _analysis("现有方法在跨设备条件下稳定性不足"),
            "correctness": _analysis("摘要中的问题、方法和结果能够互相对应"),
            "contributions": [
                _analysis("构建带设备划分的数据集并公开划分规则"),
                _analysis("提出统一训练与独立测试协议以减少数据泄漏"),
            ],
            "clarity": _analysis("变量、基线和主要指标在摘要及图注中定义清楚"),
            "gist": _analysis("论文研究跨设备条件下的稳健识别，并用独立测试验证方法"),
            "importance": _analysis("该问题决定实验室结果能否迁移到真实部署"),
            "relevance": _analysis("它可直接用于选择当前项目的划分方式和比较基线"),
            "decision": "pass3" if depth == "pass3" else ("pass2" if depth == "pass2" else "pass2"),
            "reason": _analysis("问题与当前项目直接相关，且存在可核验的实验和产物"),
        },
        "positioning": {
            "role": _analysis("可复现实验协议与强基线"),
            "reason": _analysis("它提供可直接复用的划分、指标和消融设计"),
        },
        "external_context": [],
    }
    if depth in {"pass2", "pass3"}:
        record["pass2"] = {
            "method": _analysis("方法由标准化预处理、共享编码器和域约束损失组成") + _analysis("训练与评估严格按设备隔离"),
            "claims": [{
                "claim": _analysis("在未见设备上优于统一训练的基线"),
                "evidence": "Table 2 reports 81.4 versus 76.2 under the device-held-out split.",
                "locator": "Table 2, device-held-out column",
            }],
            "figure_status": "reviewed",
            "figures": [{
                "locator": "Figure 3",
                "experiment": _analysis("比较不同域约束强度下的跨设备准确率"),
                "control": _analysis("相同编码器但不使用域约束损失"),
                "finding": _analysis("中等约束在三个设备上均改善结果，过强约束会下降"),
                "assessment": "supports",
                "evidence": "All three device curves peak near lambda=0.2; error bars overlap less than at lambda=0.",
            }],
            "limitations": {
                "status": "inferred",
                "items": [{
                    "text": _analysis("测试只覆盖同一采集环境，无法判断环境变化与设备变化的交互"),
                    "basis": "analyst_inferred",
                    "evidence": "The dataset section lists one room and one acquisition pipeline.",
                    "locator": "Section 4.1, Dataset",
                }],
            },
            "questions": [_analysis("不同环境与不同设备同时变化时，收益是否仍能保持")],
        }
    if depth == "pass3":
        record["pass3"] = {
            "assumptions": [{
                "text": _analysis("设备身份在训练阶段可获得且设备集合相对稳定"),
                "basis": "implicit",
                "evidence": "The domain loss consumes device labels for every training sample.",
                "locator": "Section 3.2, Equation 4",
            }],
            "reviewer_questions": [
                _analysis("设备标签缺失或错误时，方法相对无域标签基线会退化多少"),
                _analysis("是否用嵌套验证选择约束强度，避免测试设备参与调参"),
            ],
            "reproduction": {
                "status": "artifact_evaluated",
                "evidence": "Repository contains the split files, pinned dependencies, and a smoke-test command; results were not rerun here.",
            },
            "next_steps": [
                _analysis("增加跨环境与跨设备的二维留出实验以分离两类域偏移"),
                _analysis("在设备标签不可用时比较聚类域标签与域不变训练"),
            ],
        }
    return record


def make_depth_exception(required_depth="pass2"):
    return {
        "required_depth": required_depth,
        "code": "retrieval_failed",
        "reason": "已核对开放入口和出版页，但当前未取得可核验全文。",
        "attempted_sources": [
            "publisher landing page",
            "OpenAlex open_access location",
            "title search for author manuscript",
        ],
        "last_attempted": "2026-07-19",
    }


def make_search_log():
    return {
        "date": "2026-07-19",
        "databases": [{
            "name": "OpenAlex",
            "platform": "OpenAlex API",
            "url": "https://api.openalex.org",
        }],
        "queries": [{
            "db": "OpenAlex",
            "platform": "OpenAlex API",
            "cluster": "test topic",
            "string": "title.search:Evidence-Aware Reading",
            "hits": 2,
            "date": "2026-07-19",
        }],
        "inclusion": ["主题相关且存在性已确认"],
        "exclusion": ["主题不相关或无法确认存在性"],
        "deduplication": {
            "method": "DOI 优先，标题与年份回退",
            "software": "lit-scout fixture dedup",
        },
        "counts": {
            "found": 2,
            "after_dedup": 1,
            "screened": 1,
            "records_excluded": 0,
            "fulltext_sought": 1,
            "not_retrieved": 0,
            "fulltext_assessed": 1,
            "reports_excluded": 0,
            "included": 1,
        },
        "exclusion_reasons": [],
        "supplementary_searches": [],
    }


def make_paper():
    title = "Evidence-Aware Reading for Reliable Research"
    return {
        "title": title,
        "slug": bo.make_slug(title, 2024),
        "authors": ["Ada Lovelace", "Alan Turing"],
        "year": 2024,
        "input_year": 2024,
        "venue": "Verified Systems Conference",
        "doi": "10.5555/verified.2024",
        "arxiv": "",
        "id": "doi:10.5555/verified.2024",
        "cited": 4,
        "code_repo": "none-found",
        "code_meta": None,
        "trust": {
            "is_retracted": False,
            "venue_type": "conference",
            "peer_reviewed": True,
            "citation_velocity": 2.0,
            "venue_quality": None,
            "version_status": "published",
        },
        "refs": [],
        "oaid": "",
        "abstract": "A controlled study of evidence-aware reading.",
        "tldr": "The study tests an evidence-aware reading protocol.",
        "work_type": "proceedings-article",
        "version_status": "published",
        "enrichment_errors": [],
        "enrich_match_score": 1.0,
    }


class SummaryPipelineTest(unittest.TestCase):
    def test_sota_audit_accepts_traceable_quantitative_and_qualitative_rows(self):
        slug = make_paper()["slug"]
        issues = co.audit_sota_records([
            {
                "slug": slug,
                "kind": "quantitative",
                "metric": "CER↓",
                "value": "+60pp",
                "evidence": "The abstract reports an improvement exceeding 60 percentage points.",
                "source": "doi:10.5555/verified.2024",
                "locator": "Abstract",
            },
            {
                "slug": slug,
                "kind": "qualitative",
                "metric": "读取文本",
                "value": "可行",
                "evidence": "The experiment recovers recognizable text.",
                "source": "doi:10.5555/verified.2024",
            },
        ], {slug})
        self.assertTrue(all(not values for values in issues.values()), issues)

    def test_sota_audit_rejects_unconfirmed_invalid_and_untraceable_rows(self):
        issues = co.audit_sota_records([
            {
                "slug": "NotConfirmed",
                "kind": "numeric",
                "metric": "CER",
                "value": "—",
                "evidence": "",
                "source": "",
            },
            {
                "slug": make_paper()["slug"],
                "kind": "quantitative",
                "metric": "CER",
                "value": "better",
                "evidence": "Reported as better.",
                "source": "doi:10.5555/verified.2024",
                "locator": "",
            },
        ], {make_paper()["slug"]})
        self.assertTrue(issues["slug"])
        self.assertTrue(issues["kind"])
        self.assertTrue(issues["provenance"])
        self.assertTrue(issues["quantitative"])

    def test_seed_audit_requires_confirmed_slug_but_only_warns_on_new_role(self):
        slug = make_paper()["slug"]
        failures, warnings = co.audit_seed_records([
            {"slug": slug, "role": "关键复现"},
            {"slug": "NotConfirmed", "role": "必读"},
        ], {slug})
        self.assertEqual(len(failures), 1)
        self.assertEqual(len(warnings), 1)

    def test_techreport_override_preserves_source_type_and_refreshes_trust(self):
        paper = make_paper()
        bo.apply_manual_overrides([paper], {
            paper["slug"]: {
                "bibtype": "techreport",
                "reason": "Verified institutional technical report",
            }
        })
        self.assertEqual(paper["work_type"], "proceedings-article")
        self.assertEqual(paper["bibtype_override"], "techreport")
        self.assertEqual(paper["trust"]["venue_type"], "report")
        self.assertIsNone(paper["trust"]["peer_reviewed"])
        self.assertEqual(co.trust_override_inconsistencies([paper]), [])

    def test_checker_detects_stale_techreport_trust(self):
        paper = make_paper()
        paper["bibtype_override"] = "techreport"
        issues = co.trust_override_inconsistencies([paper])
        self.assertEqual(len(issues), 1)
        self.assertIn(paper["slug"], issues[0])

    def test_paper_detail_rank_prioritizes_seeds_then_read_depth(self):
        seed = {"slug": "Seed", "cited": 1, "paper_summary": {"read_depth": "pass1"}}
        deep = {"slug": "Deep", "cited": 2, "paper_summary": {"read_depth": "pass3"}}
        shallow = {"slug": "Shallow", "cited": 100, "paper_summary": {"read_depth": "pass1"}}
        ranked = sorted(
            [shallow, deep, seed],
            key=lambda paper: bo.paper_detail_rank(paper, {"Seed": 0}),
        )
        self.assertEqual([paper["slug"] for paper in ranked], ["Seed", "Deep", "Shallow"])

    def test_legacy_summary_is_preserved_and_marked(self):
        record = bo.normalize_summary_record({
            "summary": "旧版摘要原文",
            "source_type": "abstract",
            "source_url_or_id": "doi:10.1/old",
        })
        self.assertEqual(record["status"], "legacy")
        self.assertEqual(record["summary"], "旧版摘要原文")
        self.assertEqual(record["source_scope"], "abstract")

    def test_missing_summary_uses_explicit_metadata_fallback(self):
        record = bo.normalize_summary_record(None, {"tldr": "仅 metadata 生成的一句话。"})
        self.assertEqual(record["status"], "not_provided")
        self.assertEqual(record["summary"], "仅 metadata 生成的一句话。")
        self.assertIn("metadata TL;DR", record["note"])

    def test_structured_status_does_not_hide_wrong_schema(self):
        record = bo.normalize_summary_record({
            "schema_version": 1,
            "status": "structured",
            "read_depth": "pass1",
            "source_scope": "abstract",
        })
        self.assertEqual(record["schema_version"], 1)
        fails, _ = co.validate_paper_summary(record, "WrongSchema2024")
        self.assertTrue(any("schema_version" in item for item in fails))

    def test_structured_summary_renders_all_depth_sections(self):
        record = bo.normalize_summary_record(make_summary("pass3"))
        obsidian = "\n".join(bo.render_summary_obsidian(record))
        report = "\n".join(bo.render_summary_report(record))
        for heading in ("第一遍：筛选与五问", "第二遍：方法、主张与证据", "第三遍：Reviewer 复核", "来源证据"):
            self.assertIn(heading, obsidian)
        self.assertIn("精炼总结", report)
        self.assertIn("核心要点", report)
        self.assertIn("深读价值", report)
        self.assertNotIn("Reviewer 问题", report)

    def test_shallow_reads_keep_three_pass_outline_with_explicit_stops(self):
        headings = ("第一遍：筛选与五问", "第二遍：方法、主张与证据", "第三遍：Reviewer 复核")
        expected_markers = {"pass1": 2, "pass2": 1, "pass3": 0}
        for depth, marker_count in expected_markers.items():
            with self.subTest(depth=depth):
                record = bo.normalize_summary_record(make_summary(depth))
                note = "\n".join(bo.render_summary_obsidian(record))
                for heading in headings:
                    self.assertIn(heading, note)
                self.assertEqual(note.count("> 状态: 未进入"), marker_count)

    def test_valid_pass3_contract(self):
        fails, warns = co.validate_paper_summary(make_summary("pass3"), "Good2024")
        self.assertEqual(fails, [])
        self.assertEqual(warns, [])

    def test_pass1_can_disclose_metadata_and_secondary_scope(self):
        record = make_summary("pass1")
        record["source_scope"] = "metadata+secondary"
        fails, _ = co.validate_paper_summary(record, "Historical1985")
        self.assertEqual(fails, [])

        record["read_depth"] = "pass2"
        record["pass1"]["decision"] = "pass2"
        record["pass2"] = make_summary("pass2")["pass2"]
        fails, _ = co.validate_paper_summary(record, "Historical1985")
        self.assertTrue(any("不能只用 metadata+secondary" in item for item in fails))

    def test_depth_exception_requires_retrieval_audit(self):
        record = make_summary("pass1")
        record["depth_exception"] = make_depth_exception("pass2")
        fails, warns = co.validate_paper_summary(record, "Unavailable2024")
        self.assertEqual(fails, [])
        self.assertTrue(any("阅读深度例外" in item for item in warns))

        record["depth_exception"].pop("last_attempted")
        fails, _ = co.validate_paper_summary(record, "Unavailable2024")
        self.assertTrue(any("last_attempted" in item for item in fails))

    def test_depth_exception_cannot_hide_available_fulltext(self):
        record = make_summary("pass1")
        record["source_scope"] = "fulltext"
        record["depth_exception"] = make_depth_exception("pass2")
        fails, _ = co.validate_paper_summary(record, "Available2024")
        self.assertTrue(any("source_scope 已是全文" in item for item in fails))

    def test_formal_depth_gate_requires_pass2_and_core_pass3(self):
        ordinary = make_paper()
        ordinary["paper_summary"] = make_summary("pass1")
        corpus = {"papers": [ordinary]}
        fails, exceptions = co.audit_formal_read_depth(corpus)
        self.assertEqual(len(fails), 1)
        self.assertEqual(exceptions, [])

        ordinary["paper_summary"]["depth_exception"] = make_depth_exception("pass2")
        fails, exceptions = co.audit_formal_read_depth(corpus)
        self.assertEqual(fails, [])
        self.assertEqual(len(exceptions), 1)

        core = copy.deepcopy(make_paper())
        core["slug"] = "Core2024"
        core["paper_summary"] = make_summary("pass2")
        corpus = {"papers": [core], "seeds": [{"slug": "Core2024", "role": "必读"}]}
        fails, _ = co.audit_formal_read_depth(corpus)
        self.assertTrue(any("未达到 pass3" in item for item in fails))

    def test_search_log_requires_dedup_and_flow_counts(self):
        search_log = make_search_log()
        search_log.pop("deduplication")
        search_log["counts"].pop("screened")
        fails, _ = co.validate_search_log(search_log, included_count=1)
        self.assertTrue(any("deduplication 必须是对象" in item for item in fails))
        self.assertTrue(any("counts.screened" in item for item in fails))

    def test_search_log_accepts_reproducible_schema(self):
        fails, warns = co.validate_search_log(make_search_log(), included_count=1)
        self.assertEqual(fails, [])
        self.assertEqual(warns, [])

    def test_search_log_rejects_inconsistent_flow_counts(self):
        search_log = make_search_log()
        search_log["counts"]["records_excluded"] = 1
        fails, _ = co.validate_search_log(search_log, included_count=1)
        self.assertTrue(any("screened 必须等于" in item for item in fails))

    def test_supplementary_search_requires_source(self):
        search_log = make_search_log()
        search_log["supplementary_searches"] = [{
            "method": "backward citation chasing",
            "source": "",
            "date": "2026-07-19",
            "results": 0,
        }]
        fails, _ = co.validate_search_log(search_log, included_count=1)
        self.assertTrue(any("supplementary_searches[0].source" in item for item in fails))

    def test_claim_without_locator_fails(self):
        record = make_summary("pass2")
        record["pass2"]["claims"][0]["locator"] = ""
        fails, _ = co.validate_paper_summary(record, "Bad2024")
        self.assertTrue(any("claim/evidence/locator" in item for item in fails))

    def test_old_v2_without_overview_is_compatible_but_warned(self):
        record = make_summary("pass2")
        record.pop("overview")
        fails, warns = co.validate_paper_summary(record, "OldV2")
        self.assertEqual(fails, [])
        self.assertTrue(any("缺 overview" in item for item in warns))
        rendered = "\n".join(bo.render_summary_report(record))
        self.assertIn("精炼总结", rendered)
        self.assertIn("主要边界", rendered)

    def test_malformed_overview_fails(self):
        record = make_summary("pass1")
        record["overview"]["key_points"] = []
        fails, _ = co.validate_paper_summary(record, "BadOverview")
        self.assertTrue(any("overview.key_points" in item for item in fails))

    def test_depth_and_first_pass_decision_must_agree(self):
        record = make_summary("pass3")
        record["pass1"]["decision"] = "pass2"
        fails, _ = co.validate_paper_summary(record, "DecisionMismatch2024")
        self.assertTrue(any("read_depth=pass3" in item for item in fails))

    def test_unassessed_limitations_cannot_contain_items(self):
        record = make_summary("pass2")
        record["pass2"]["limitations"]["status"] = "not_assessed"
        fails, _ = co.validate_paper_summary(record, "LimitationMismatch2024")
        self.assertTrue(any("仍填写了 items" in item for item in fails))

    def test_external_context_does_not_inflate_summary_length(self):
        record = {
            "pass1": {"gist": "正文"},
            "external_context": [{"text": "外部材料" * 500}],
        }
        self.assertEqual(co.summary_prose_chars(record), 2)

    def test_voice_scan_excludes_quoted_evidence(self):
        record = make_summary("pass2")
        record["pass1"]["gist"] = "ANALYSIS_MARKER"
        record["pass2"]["claims"][0]["evidence"] = "EVIDENCE_MARKER"
        prose = cv.summary_prose(record)
        self.assertIn("ANALYSIS_MARKER", prose)
        self.assertNotIn("EVIDENCE_MARKER", prose)

    def test_voice_read_closes_utf8_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "voice.txt")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("中文摘要")
            self.assertEqual(cv._read(path), "中文摘要")

    def test_offline_end_to_end_build_and_check(self):
        paper = make_paper()
        summary = make_summary("pass2")
        verdict = {"confirmed": [{"title": paper["title"], "year": 2024}], "review": [], "rejected": []}
        with tempfile.TemporaryDirectory() as tmp:
            verdict_path = os.path.join(tmp, "verdict.json")
            summaries_path = os.path.join(tmp, "summaries.json")
            search_log_path = os.path.join(tmp, "search_log.json")
            overrides_path = os.path.join(tmp, "manual_overrides.json")
            out = os.path.join(tmp, "out")
            with open(verdict_path, "w", encoding="utf-8") as fh:
                json.dump(verdict, fh, ensure_ascii=False)
            with open(summaries_path, "w", encoding="utf-8") as fh:
                json.dump({paper["slug"]: summary}, fh, ensure_ascii=False)
            with open(search_log_path, "w", encoding="utf-8") as fh:
                json.dump(make_search_log(), fh, ensure_ascii=False)
            with open(overrides_path, "w", encoding="utf-8") as fh:
                json.dump({paper["slug"]: {
                    "bibtype": "techreport",
                    "reason": "Verified institutional technical report",
                }}, fh, ensure_ascii=False)

            with mock.patch.object(bo, "enrich", side_effect=lambda _rec, _codes: copy.deepcopy(paper)), \
                    mock.patch.object(sys, "argv", [
                        "build_outputs.py", "--verdict", verdict_path, "--out", out,
                        "--topic", "summary regression", "--summaries", summaries_path,
                        "--search-log", search_log_path, "--overrides", overrides_path,
                    ]), contextlib.redirect_stdout(io.StringIO()):
                bo.main()

            with open(os.path.join(out, "corpus.json"), encoding="utf-8") as fh:
                corpus = json.load(fh)
            with open(os.path.join(out, "project.json"), encoding="utf-8") as fh:
                project = json.load(fh)
            self.assertEqual(corpus["summary_schema_version"], 2)
            self.assertEqual(corpus["output_schema_version"], 2)
            self.assertEqual(corpus["papers"][0]["paper_summary"]["status"], "structured")
            self.assertEqual(corpus["papers"][0]["work_type"], "proceedings-article")
            self.assertEqual(corpus["papers"][0]["trust"]["venue_type"], "report")
            self.assertIsNone(corpus["papers"][0]["trust"]["peer_reviewed"])
            self.assertEqual(corpus["search_log"]["counts"]["after_dedup"], 1)
            self.assertEqual(project["paper_count"], 1)
            self.assertEqual(project["paper_index"], "papers/_index.md")
            with open(os.path.join(out, "report.md"), encoding="utf-8") as fh:
                report = fh.read()
            with open(os.path.join(out, "obsidian", paper["slug"] + ".md"), encoding="utf-8") as fh:
                note = fh.read()
            with open(os.path.join(out, "papers", paper["slug"] + ".md"), encoding="utf-8") as fh:
                detail = fh.read()
            with open(os.path.join(out, "papers", "_index.md"), encoding="utf-8") as fh:
                paper_index = fh.read()
            with open(os.path.join(out, "search-strategy.md"), encoding="utf-8") as fh:
                search_strategy = fh.read()
            with open(os.path.join(out, "verified.bib"), encoding="utf-8") as fh:
                bib = fh.read()
            self.assertIn("**精炼总结**", report)
            self.assertIn(f"papers/{paper['slug']}.md", report)
            self.assertIn(f"]({paper['slug']}.md)", paper_index)
            for heading in ("### 第一遍：筛选与五问", "### 第二遍：方法、主张与证据",
                            "### 第三遍：Reviewer 复核"):
                self.assertIn(heading, note)
                self.assertIn(heading, detail)
            self.assertEqual(note.count("> 状态: 未进入"), 1)
            self.assertEqual(detail.count("> 状态: 未进入"), 1)
            self.assertIn("[返回项目总览](../report.md)", detail)
            self.assertIn("| 信息源 | 平台 |", search_strategy)
            self.assertIn("OpenAlex API", search_strategy)
            self.assertIn("## 去重方法", search_strategy)
            self.assertIn("## 文献流（PRISMA 式计数）", search_strategy)
            self.assertIn("## 验证门结果（存在性核验）", search_strategy)
            self.assertIn("@techreport{", bib)
            self.assertIn("技术报告(评审状态未定)", report)
            self.assertIn("venue_type: report", detail)
            self.assertIn("peer_reviewed: None", detail)

            with mock.patch.object(sys, "argv", [
                    "check_outputs.py", "--verdict", verdict_path, "--out", out, "--mode", "landscape",
                    ]), contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaises(SystemExit) as exited:
                    co.main()
            self.assertEqual(exited.exception.code, 0)

    def test_landscape_rejects_legacy_single_paragraph_summary(self):
        paper = make_paper()
        verdict = {"confirmed": [{"title": paper["title"], "year": 2024}], "review": [], "rejected": []}
        legacy = {
            paper["slug"]: {
                "summary": "这仍是旧版单段摘要，不能冒充 Keshav 三遍阅读记录。",
                "source_type": "abstract",
                "source_url_or_id": "doi:10.5555/verified.2024",
            }
        }
        with tempfile.TemporaryDirectory() as tmp:
            verdict_path = os.path.join(tmp, "verdict.json")
            summaries_path = os.path.join(tmp, "summaries.json")
            out = os.path.join(tmp, "out")
            with open(verdict_path, "w", encoding="utf-8") as fh:
                json.dump(verdict, fh, ensure_ascii=False)
            with open(summaries_path, "w", encoding="utf-8") as fh:
                json.dump(legacy, fh, ensure_ascii=False)

            with mock.patch.object(bo, "enrich", side_effect=lambda _rec, _codes: copy.deepcopy(paper)), \
                    mock.patch.object(sys, "argv", [
                        "build_outputs.py", "--verdict", verdict_path, "--out", out,
                        "--topic", "legacy regression", "--summaries", summaries_path,
                    ]), contextlib.redirect_stdout(io.StringIO()):
                bo.main()

            checker_output = io.StringIO()
            with mock.patch.object(sys, "argv", [
                    "check_outputs.py", "--verdict", verdict_path, "--out", out, "--mode", "landscape",
                    ]), contextlib.redirect_stdout(checker_output):
                with self.assertRaises(SystemExit) as exited:
                    co.main()
            self.assertEqual(exited.exception.code, 1)
            self.assertIn("[FAIL] schema:all-summaries-structured", checker_output.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
