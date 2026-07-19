#!/usr/bin/env python
"""check_outputs.py — lit-scout 输出一致性校验器。

校验 build_outputs.py 产物与 verdict.json 是否一致、是否符合 skill 约定。
用法: python check_outputs.py --verdict verdict.json --out <dir>
退出码: 全过 0, 有 FAIL 1。
"""
import sys, json, re, os, argparse
from datetime import date


def read_text(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def read_json(path):
    return json.loads(read_text(path))


SUMMARY_DEPTHS = {"pass1", "pass2", "pass3"}
SUMMARY_SCOPES = {"metadata+secondary", "abstract", "abstract+figures", "fulltext", "fulltext+artifacts"}
SUMMARY_MIN_CHARS = {"pass1": 180, "pass2": 600, "pass3": 1000}
SUMMARY_DEPTH_RANK = {"pass1": 1, "pass2": 2, "pass3": 3}
FULLTEXT_SCOPES = {"fulltext", "fulltext+artifacts"}
DEPTH_EXCEPTION_CODES = {"fulltext_unavailable", "retrieval_failed", "access_restricted", "source_incomplete"}
DEEP_SEED_ROLES = {"当前SOTA", "直接竞品", "必读"}
ALLOWED_SEED_ROLES = {"奠基", "里程碑", "方法基座", "当前SOTA", "直接竞品", "最新近邻", "必读"}
SOTA_KINDS = {"quantitative", "qualitative"}
SOTA_PLACEHOLDERS = {"", "—", "-", "n/a", "na", "none", "unknown", "未提供", "缺失"}
OVERVIEW_MIN_CHARS = 220
OVERVIEW_MAX_CHARS = 600
SUMMARY_PROSE_KEYS = {
    "category", "context", "correctness", "contributions", "clarity", "gist", "importance", "relevance",
    "reason", "method", "claim", "experiment", "control", "finding", "text", "questions",
    "reviewer_questions", "next_steps", "role",
}


def _present(value):
    return bool(isinstance(value, str) and value.strip()
                and value.strip().lower() not in SOTA_PLACEHOLDERS)


def audit_sota_records(records, confirmed_slugs):
    """按可回查性审计 SOTA/能力对照输入，返回分项问题。"""
    issues = {"shape": [], "slug": [], "kind": [], "provenance": [], "quantitative": []}
    if not isinstance(records, list):
        issues["shape"].append("sota 必须是数组")
        return issues
    for idx, row in enumerate(records):
        label = f"sota[{idx}]"
        if not isinstance(row, dict):
            issues["shape"].append(f"{label} 必须是对象")
            continue
        slug = row.get("slug")
        if not _present(slug) or slug not in confirmed_slugs:
            issues["slug"].append(f"{label}.slug={slug!r} 非 confirmed")
        kind = row.get("kind")
        if kind not in SOTA_KINDS:
            issues["kind"].append(f"{label}.kind={kind!r} 非法")
        missing_provenance = [key for key in ("evidence", "source") if not _present(row.get(key))]
        if missing_provenance:
            issues["provenance"].append(f"{label} 缺 {','.join(missing_provenance)}")
        if kind == "quantitative":
            missing = [key for key in ("metric", "value", "locator") if not _present(row.get(key))]
            value = str(row.get("value") or "")
            if missing:
                issues["quantitative"].append(f"{label} 缺 {','.join(missing)}")
            elif not re.search(r"[+-]?(?:\d+(?:\.\d+)?|\.\d+)", value):
                issues["quantitative"].append(f"{label}.value={value!r} 不含真实数值")
    return issues


def audit_seed_records(records, confirmed_slugs):
    """返回 seeds 结构/引用错误和白名单外角色。"""
    failures, role_warnings = [], []
    if not isinstance(records, list):
        return ["seeds 必须是数组"], role_warnings
    for idx, row in enumerate(records):
        if not isinstance(row, dict):
            failures.append(f"seeds[{idx}] 必须是对象")
            continue
        slug = row.get("slug")
        if not _present(slug) or slug not in confirmed_slugs:
            failures.append(f"seeds[{idx}].slug={slug!r} 非 confirmed")
        if row.get("role") not in ALLOWED_SEED_ROLES:
            role_warnings.append(f"seeds[{idx}].role={row.get('role')!r}")
    return failures, role_warnings


def summary_prose_chars(record):
    """只计算分析性正文，不让 URL、locator 或复制的 evidence 虚增篇幅。"""
    chunks = []

    def walk(value, key=""):
        if isinstance(value, dict):
            for child_key, child in value.items():
                if child_key == "external_context":
                    continue
                walk(child, child_key)
        elif isinstance(value, list):
            for child in value:
                walk(child, key)
        elif isinstance(value, str) and key in SUMMARY_PROSE_KEYS:
            chunks.append(value)

    walk(record)
    return len(re.sub(r"\s+", "", "".join(chunks)))


def validate_depth_exception(record, slug="?"):
    """校验因原文不可得而降低阅读深度的机器可审计记录。"""
    exception = record.get("depth_exception") if isinstance(record, dict) else None
    if exception is None:
        return []
    prefix = f"{slug}: " if slug else ""
    fails = []
    if not isinstance(exception, dict):
        return [prefix + "depth_exception 必须是对象"]
    required = exception.get("required_depth")
    current = record.get("read_depth")
    if required not in {"pass2", "pass3"}:
        fails.append(prefix + f"depth_exception.required_depth 非法({required})")
    if exception.get("code") not in DEPTH_EXCEPTION_CODES:
        fails.append(prefix + f"depth_exception.code 非法({exception.get('code')})")
    if not isinstance(exception.get("reason"), str) or not exception["reason"].strip():
        fails.append(prefix + "depth_exception.reason 为空")
    attempted = exception.get("attempted_sources")
    if (not isinstance(attempted, list) or not attempted
            or any(not isinstance(item, str) or not item.strip() for item in attempted)):
        fails.append(prefix + "depth_exception.attempted_sources 必须是非空字符串数组")
    last_attempted = exception.get("last_attempted")
    if not isinstance(last_attempted, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", last_attempted):
        fails.append(prefix + "depth_exception.last_attempted 必须是 YYYY-MM-DD")
    else:
        try:
            date.fromisoformat(last_attempted)
        except ValueError:
            fails.append(prefix + "depth_exception.last_attempted 不是有效日期")
    if current in SUMMARY_DEPTH_RANK and required in SUMMARY_DEPTH_RANK:
        if SUMMARY_DEPTH_RANK[required] <= SUMMARY_DEPTH_RANK[current]:
            fails.append(prefix + "depth_exception.required_depth 必须高于当前 read_depth")
    if record.get("source_scope") in FULLTEXT_SCOPES:
        fails.append(prefix + "source_scope 已是全文，不能使用原文不可得的 depth_exception")
    return fails


def depth_exception_covers(record, required_depth):
    exception = record.get("depth_exception") if isinstance(record, dict) else None
    if not exception or validate_depth_exception(record, slug=""):
        return False
    current = record.get("read_depth")
    declared = exception.get("required_depth")
    return (current in SUMMARY_DEPTH_RANK and declared in SUMMARY_DEPTH_RANK
            and SUMMARY_DEPTH_RANK[current] < SUMMARY_DEPTH_RANK[required_depth]
            and SUMMARY_DEPTH_RANK[declared] >= SUMMARY_DEPTH_RANK[required_depth])


def required_pass3_slugs(corpus):
    """正式交付中必须第三遍审读的核心、必读、SOTA 与直接竞品。"""
    required = {row.get("slug") for row in (corpus.get("sota") or []) if row.get("slug")}
    required.update(seed.get("slug") for seed in (corpus.get("seeds") or [])
                    if seed.get("slug") and seed.get("role") in DEEP_SEED_ROLES)
    circles = corpus.get("circles") or {}
    required.update(item.get("slug") for item in (circles.get("core") or []) if item.get("slug"))
    positioning = corpus.get("positioning") or {}
    for key in ("neighbors", "must_cite"):
        required.update(item.get("slug") for item in (positioning.get(key) or []) if item.get("slug"))
    for paper in corpus.get("papers", []):
        role = str(((paper.get("paper_summary") or {}).get("positioning") or {}).get("role") or "")
        if any(keyword in role for keyword in DEEP_SEED_ROLES):
            required.add(paper.get("slug"))
    return {slug for slug in required if slug}


def audit_formal_read_depth(corpus):
    """返回正式交付的深度缺口与允许降级的可审计例外。"""
    deep_slugs = required_pass3_slugs(corpus)
    failures, exceptions = [], []
    for paper in corpus.get("papers", []):
        summary = paper.get("paper_summary") or {}
        if summary.get("status") != "structured":
            continue
        slug = paper.get("slug", "?")
        target = "pass3" if slug in deep_slugs else "pass2"
        depth = summary.get("read_depth")
        if depth not in SUMMARY_DEPTH_RANK:
            continue
        if SUMMARY_DEPTH_RANK[depth] >= SUMMARY_DEPTH_RANK[target]:
            continue
        if depth_exception_covers(summary, target):
            exceptions.append(f"{slug}({depth}->{target})")
        else:
            failures.append(f"{slug}: {depth} 未达到 {target} 且无有效 depth_exception")
    return failures, exceptions


def trust_override_inconsistencies(papers):
    """返回技术报告类型与派生 trust 口径不一致的记录。"""
    inconsistent = []
    for p in papers:
        bibtype_override = str(p.get("bibtype_override") or "").lower()
        work_type = str(p.get("work_type") or "").lower()
        if bibtype_override != "techreport" and work_type not in {"report", "techreport"}:
            continue
        trust = p.get("trust") or {}
        if trust.get("venue_type") != "report" or trust.get("peer_reviewed") is not None:
            inconsistent.append(
                f"{p.get('slug', '?')}(venue_type={trust.get('venue_type')}, "
                f"peer_reviewed={trust.get('peer_reviewed')})"
            )
    return inconsistent


def validate_search_log(search_log, included_count=0):
    """校验可复现检索日志；返回 (FAIL, WARN) 详情。"""
    fails, warns = [], []

    def valid_date(value):
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            return False
        try:
            date.fromisoformat(value)
            return True
        except ValueError:
            return False

    def nonempty(value):
        return isinstance(value, str) and bool(value.strip())

    def count_value(counts, key):
        value = counts.get(key)
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            fails.append(f"counts.{key} 必须是非负整数")
            return None
        return value

    if not isinstance(search_log, dict):
        return ["search_log 必须是对象"], warns
    global_date = search_log.get("date")
    if not valid_date(global_date):
        fails.append("date 必须是有效 YYYY-MM-DD")

    databases = search_log.get("databases")
    db_platforms = {}
    db_names = set()
    if not isinstance(databases, list) or not databases:
        fails.append("databases 必须是非空数组")
        databases = []
    for idx, item in enumerate(databases):
        if isinstance(item, str) and item.strip():
            db_names.add(item.strip())
            warns.append(f"databases[{idx}] 未区分 source/platform；建议改为对象")
        elif isinstance(item, dict):
            if not nonempty(item.get("name")):
                fails.append(f"databases[{idx}].name 为空")
            if not nonempty(item.get("platform")):
                fails.append(f"databases[{idx}].platform 为空")
            if nonempty(item.get("name")) and nonempty(item.get("platform")):
                db_names.add(item["name"])
                db_platforms[item["name"]] = item["platform"]
        else:
            fails.append(f"databases[{idx}] 必须是非空字符串或对象")

    queries = search_log.get("queries")
    if not isinstance(queries, list) or not queries:
        fails.append("queries 必须是非空数组")
        queries = []
    for idx, query in enumerate(queries):
        if not isinstance(query, dict):
            fails.append(f"queries[{idx}] 必须是对象")
            continue
        if not nonempty(query.get("db")):
            fails.append(f"queries[{idx}].db 为空")
        if not nonempty(query.get("string")):
            fails.append(f"queries[{idx}].string 为空")
        hits = query.get("hits")
        if isinstance(hits, bool) or not isinstance(hits, int) or hits < 0:
            fails.append(f"queries[{idx}].hits 必须是非负整数")
        query_date = query.get("date") or global_date
        if not valid_date(query_date):
            fails.append(f"queries[{idx}].date/global date 无效")
        db = query.get("db")
        if nonempty(db) and db not in db_names:
            warns.append(f"queries[{idx}].db 未在 databases 中声明: {db}")
        if not nonempty(query.get("platform")) and db not in db_platforms:
            warns.append(f"queries[{idx}] 未记录检索平台")

    for key in ("inclusion", "exclusion"):
        values = search_log.get(key)
        if (not isinstance(values, list) or not values
                or any(not nonempty(value) for value in values)):
            fails.append(f"{key} 必须是非空字符串数组")

    dedup = search_log.get("deduplication")
    if not isinstance(dedup, dict):
        fails.append("deduplication 必须是对象")
    else:
        for key in ("method", "software"):
            if not nonempty(dedup.get(key)):
                fails.append(f"deduplication.{key} 为空")

    counts = search_log.get("counts")
    if not isinstance(counts, dict):
        fails.append("counts 必须是对象")
        counts = {}
    found = count_value(counts, "found")
    after_dedup = count_value(counts, "after_dedup")
    screened = count_value(counts, "screened")
    records_excluded = count_value(counts, "records_excluded")
    fulltext_sought = count_value(counts, "fulltext_sought")
    not_retrieved = count_value(counts, "not_retrieved")
    fulltext_assessed = count_value(counts, "fulltext_assessed")
    reports_excluded = count_value(counts, "reports_excluded")
    included = count_value(counts, "included")
    ordered = (("after_dedup", after_dedup, "found", found),
               ("screened", screened, "after_dedup", after_dedup),
               ("records_excluded", records_excluded, "screened", screened),
               ("fulltext_sought", fulltext_sought, "screened", screened),
               ("not_retrieved", not_retrieved, "fulltext_sought", fulltext_sought),
               ("fulltext_assessed", fulltext_assessed, "fulltext_sought", fulltext_sought),
               ("reports_excluded", reports_excluded, "fulltext_assessed", fulltext_assessed),
               ("included", included, "after_dedup", after_dedup))
    for child_name, child, parent_name, parent in ordered:
        if child is not None and parent is not None and child > parent:
            fails.append(f"counts.{child_name}({child}) 不能大于 {parent_name}({parent})")
    if all(value is not None for value in (screened, records_excluded, fulltext_sought)) \
            and screened != records_excluded + fulltext_sought:
        fails.append("counts.screened 必须等于 records_excluded + fulltext_sought")
    if all(value is not None for value in (fulltext_sought, not_retrieved, fulltext_assessed)) \
            and fulltext_sought != not_retrieved + fulltext_assessed:
        fails.append("counts.fulltext_sought 必须等于 not_retrieved + fulltext_assessed")
    if included is not None and included != included_count:
        fails.append(f"counts.included({included}) 与 confirmed({included_count}) 不一致")
    if all(value is not None for value in (included, fulltext_assessed, reports_excluded, not_retrieved)) \
            and included > fulltext_assessed - reports_excluded + not_retrieved:
        fails.append("counts.included 超过全文合格项与未获取全文项可支持的上限")
    if (fulltext_assessed is not None and reports_excluded is not None
            and included_count > fulltext_assessed - reports_excluded):
        warns.append("confirmed 含未取得全文仍纳入的条目；应与 depth_exception 审计记录一致")

    reasons = search_log.get("exclusion_reasons", [])
    if not isinstance(reasons, list):
        fails.append("exclusion_reasons 必须是数组")
        reasons = []
    reason_total = 0
    reason_counts_valid = True
    for idx, item in enumerate(reasons):
        if not isinstance(item, dict) or not nonempty(item.get("reason")):
            fails.append(f"exclusion_reasons[{idx}].reason 为空")
            reason_counts_valid = False
            continue
        value = item.get("count")
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            fails.append(f"exclusion_reasons[{idx}].count 必须是非负整数")
            reason_counts_valid = False
        else:
            reason_total += value
    if reports_excluded and not reasons:
        warns.append("存在全文资格排除但未提供 exclusion_reasons 分项")
    elif (reports_excluded is not None and reasons and reason_counts_valid
          and reason_total != reports_excluded):
        warns.append(
            f"exclusion_reasons 合计 {reason_total} 与 counts.reports_excluded {reports_excluded} 不一致"
        )

    supplementary = search_log.get("supplementary_searches", [])
    if not isinstance(supplementary, list):
        fails.append("supplementary_searches 必须是数组")
        supplementary = []
    for idx, item in enumerate(supplementary):
        if not isinstance(item, dict):
            fails.append(f"supplementary_searches[{idx}] 必须是对象")
            continue
        if not nonempty(item.get("method")):
            fails.append(f"supplementary_searches[{idx}].method 为空")
        if not nonempty(item.get("source") or item.get("seed")):
            fails.append(f"supplementary_searches[{idx}].source 为空")
        if not valid_date(item.get("date")):
            fails.append(f"supplementary_searches[{idx}].date 无效")
        results = item.get("results")
        if isinstance(results, bool) or not isinstance(results, int) or results < 0:
            fails.append(f"supplementary_searches[{idx}].results 必须是非负整数")
    return fails, warns


def validate_paper_summary(record, slug="?"):
    """返回 (FAIL 详情, WARN 详情)；篇幅不足警告，事实/证据契约破坏失败。"""
    fails, warns = [], []

    def fail(message):
        fails.append(f"{slug}: {message}")

    def nonempty(value):
        return isinstance(value, str) and bool(value.strip())

    if not isinstance(record, dict):
        return [f"{slug}: paper_summary 不是对象"], warns
    status = record.get("status")
    if status == "legacy":
        if not nonempty(record.get("summary")):
            fail("旧版 summary 为空")
        warns.append(f"{slug}: 仍是旧版单段摘要，未完成三遍阅读结构")
        return fails, warns
    if status == "not_provided":
        warns.append(f"{slug}: 未提供结构化总结，仅使用 metadata TL;DR 回退")
        return fails, warns
    if status != "structured":
        return [f"{slug}: 摘要状态无效({status or 'missing'})"], warns
    if record.get("schema_version") != 2:
        fail("structured 摘要的 schema_version 必须为 2")

    overview = record.get("overview")
    if overview is None:
        warns.append(f"{slug}: 缺 overview；构建器会兼容合成，但建议重新提取项目级精炼总结")
    elif not isinstance(overview, dict):
        fail("overview 必须是对象")
    else:
        if not nonempty(overview.get("summary")):
            fail("overview.summary 为空")
        else:
            overview_chars = len(re.sub(r"\s+", "", overview["summary"]))
            if not OVERVIEW_MIN_CHARS <= overview_chars <= OVERVIEW_MAX_CHARS:
                warns.append(f"{slug}: overview.summary 为 {overview_chars} 字，建议控制在 "
                             f"{OVERVIEW_MIN_CHARS}-{OVERVIEW_MAX_CHARS} 字")
        points = overview.get("key_points")
        if (not isinstance(points, list) or not 1 <= len(points) <= 3
                or any(not nonempty(point) for point in points)):
            fail("overview.key_points 必须含 1-3 条非空字符串")
        if not nonempty(overview.get("read_for")):
            fail("overview.read_for 为空")

    depth, scope = record.get("read_depth"), record.get("source_scope")
    if depth not in SUMMARY_DEPTHS:
        fail(f"read_depth 非法({depth})")
    if scope not in SUMMARY_SCOPES:
        fail(f"source_scope 非法({scope})")
    if not nonempty(record.get("source_url_or_id")):
        fail("缺 source_url_or_id")
    exception_fails = validate_depth_exception(record, slug)
    fails.extend(exception_fails)
    if record.get("depth_exception") and not exception_fails:
        exception = record["depth_exception"]
        warns.append(f"{slug}: 阅读深度例外({depth}->{exception['required_depth']}, {exception['code']})")

    p1 = record.get("pass1")
    if not isinstance(p1, dict):
        fail("缺 pass1 对象")
        p1 = {}
    for key in ("category", "context", "correctness", "clarity", "gist", "importance", "relevance", "reason"):
        if not nonempty(p1.get(key)):
            fail(f"pass1.{key} 为空")
    if not isinstance(p1.get("contributions"), list) or not any(nonempty(x) for x in p1.get("contributions", [])):
        fail("pass1.contributions 必须是非空字符串数组")
    if p1.get("decision") not in {"stop", "pass2", "pass3"}:
        fail(f"pass1.decision 非法({p1.get('decision')})")
    elif depth == "pass2" and p1.get("decision") == "stop":
        fail("read_depth=pass2 与 pass1.decision=stop 矛盾")
    elif depth == "pass3" and p1.get("decision") != "pass3":
        fail(f"read_depth=pass3 要求 pass1.decision=pass3，当前为 {p1.get('decision')}")

    def validate_pass2():
        if scope not in {"abstract+figures", "fulltext", "fulltext+artifacts"}:
            fail(f"{depth} 不能只用 {scope or 'unknown'}")
        p2 = record.get("pass2")
        if not isinstance(p2, dict):
            fail("缺 pass2 对象")
            return
        if not nonempty(p2.get("method")):
            fail("pass2.method 为空")
        claims = p2.get("claims")
        if not isinstance(claims, list) or not claims:
            fail("pass2.claims 必须至少含一条主张-证据对")
        else:
            for idx, claim in enumerate(claims):
                if not isinstance(claim, dict) or not all(nonempty(claim.get(k)) for k in ("claim", "evidence", "locator")):
                    fail(f"pass2.claims[{idx}] 缺 claim/evidence/locator")
        fstatus = p2.get("figure_status")
        if fstatus not in {"reviewed", "not_available", "not_applicable", "not_assessed"}:
            fail(f"pass2.figure_status 非法({fstatus})")
        figures = p2.get("figures")
        if not isinstance(figures, list):
            fail("pass2.figures 必须是数组")
            figures = []
        if fstatus == "reviewed" and not figures:
            fail("figure_status=reviewed 但 figures 为空")
        if fstatus != "reviewed" and figures:
            fail(f"figure_status={fstatus} 但仍填写了 figures")
        for idx, fig in enumerate(figures):
            required = ("locator", "experiment", "control", "finding", "assessment", "evidence")
            if not isinstance(fig, dict) or not all(nonempty(fig.get(k)) for k in required):
                fail(f"pass2.figures[{idx}] 缺 {','.join(required)}")
            elif fig.get("assessment") not in {"supports", "partial", "unclear", "contradicts"}:
                fail(f"pass2.figures[{idx}].assessment 非法({fig.get('assessment')})")
        limitations = p2.get("limitations")
        if not isinstance(limitations, dict):
            fail("pass2.limitations 必须是对象")
            limitations = {}
        lstatus = limitations.get("status")
        if lstatus not in {"reported", "inferred", "none_found", "not_assessed"}:
            fail(f"pass2.limitations.status 非法({lstatus})")
        items = limitations.get("items")
        if not isinstance(items, list):
            fail("pass2.limitations.items 必须是数组")
            items = []
        if lstatus in {"reported", "inferred"} and not items:
            fail(f"limitations.status={lstatus} 但 items 为空")
        if lstatus in {"none_found", "not_assessed"} and items:
            fail(f"limitations.status={lstatus} 但仍填写了 items")
        for idx, item in enumerate(items):
            if not isinstance(item, dict) or not all(nonempty(item.get(k)) for k in ("text", "basis", "evidence", "locator")):
                fail(f"pass2.limitations.items[{idx}] 缺 text/basis/evidence/locator")
            elif item.get("basis") not in {"author_stated", "analyst_inferred"}:
                fail(f"pass2.limitations.items[{idx}].basis 非法({item.get('basis')})")
        questions = p2.get("questions")
        if not isinstance(questions, list):
            fail("pass2.questions 必须是数组")
        elif any(not nonempty(question) for question in questions):
            fail("pass2.questions 只能包含非空字符串")

    if depth in {"pass2", "pass3"}:
        validate_pass2()

    if depth == "pass3":
        if scope not in {"fulltext", "fulltext+artifacts"}:
            fail(f"pass3 必须基于全文，当前 source_scope={scope}")
        p3 = record.get("pass3")
        if not isinstance(p3, dict):
            fail("缺 pass3 对象")
            p3 = {}
        assumptions = p3.get("assumptions")
        if not isinstance(assumptions, list) or not assumptions:
            fail("pass3.assumptions 必须是非空数组")
        else:
            for idx, item in enumerate(assumptions):
                if not isinstance(item, dict) or not all(nonempty(item.get(k)) for k in ("text", "basis", "evidence", "locator")):
                    fail(f"pass3.assumptions[{idx}] 缺 text/basis/evidence/locator")
                elif item.get("basis") not in {"explicit", "implicit", "analyst_inferred"}:
                    fail(f"pass3.assumptions[{idx}].basis 非法({item.get('basis')})")
        for key in ("reviewer_questions", "next_steps"):
            value = p3.get(key)
            if not isinstance(value, list) or not any(nonempty(x) for x in value):
                fail(f"pass3.{key} 必须是非空字符串数组")
        reproduction = p3.get("reproduction")
        if not isinstance(reproduction, dict):
            fail("pass3.reproduction 必须是对象")
            reproduction = {}
        rstatus = reproduction.get("status")
        if rstatus not in {"not_assessed", "artifact_available", "artifact_evaluated", "reproduced", "replicated"}:
            fail(f"pass3.reproduction.status 非法({rstatus})")
        if rstatus != "not_assessed" and not nonempty(reproduction.get("evidence")):
            fail(f"reproduction.status={rstatus} 但 evidence 为空")

    positioning = record.get("positioning")
    if not isinstance(positioning, dict) or not all(nonempty(positioning.get(k)) for k in ("role", "reason")):
        fail("positioning.role/reason 必须非空")
    external = record.get("external_context", [])
    if not isinstance(external, list):
        fail("external_context 必须是数组")
    else:
        for idx, item in enumerate(external):
            if not isinstance(item, dict) or not all(nonempty(item.get(k)) for k in ("text", "source", "evidence")):
                fail(f"external_context[{idx}] 缺 text/source/evidence")

    if depth in SUMMARY_MIN_CHARS:
        chars = summary_prose_chars(record)
        minimum = SUMMARY_MIN_CHARS[depth]
        if chars < minimum:
            warns.append(f"{slug}: {depth} 分析性正文仅 {chars} 字，建议至少 {minimum} 字；不要用复制 evidence 凑数")
    return fails, warns


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verdict", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--mode", default="",
                    help="模式: landscape|positioning|seed|tracking; 各自额外校验对应招牌产物")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    fails, checks = [], []

    def ck(name, ok, detail=""):
        checks.append((name, "PASS" if ok else "FAIL", detail))
        if not ok:
            fails.append(name)

    def warn(name, ok, detail=""):  # 不影响退出码, 仅提示
        checks.append((name, "PASS" if ok else "WARN", detail))

    v = read_json(a.verdict)
    conf = v.get("confirmed", [])
    O = a.out

    # 1) 必需文件存在
    req = ["corpus.json", "report.md", "verified.bib", "verified.ris", "verified.csl.json", "verified.enw",
           "needs-review.md", "rejected.md", os.path.join("obsidian", "_MOC.md")]
    for f in req:
        ck(f"file:{f}", os.path.exists(os.path.join(O, f)))

    if not os.path.exists(os.path.join(O, "corpus.json")):
        report(checks, fails)
        sys.exit(1)
    corpus = read_json(os.path.join(O, "corpus.json"))
    papers = corpus.get("papers", [])
    layout_v2 = corpus.get("output_schema_version", 1) >= 2
    if layout_v2:
        for f in ("project.json", os.path.join("papers", "_index.md")):
            ck(f"file:{f}", os.path.exists(os.path.join(O, f)))
    bib = read_text(os.path.join(O, "verified.bib"))
    notes = [f for f in os.listdir(os.path.join(O, "obsidian")) if f.endswith(".md") and f != "_MOC.md"]
    detail_dir = os.path.join(O, "papers")
    detail_notes = ([f for f in os.listdir(detail_dir) if f.endswith(".md") and f != "_index.md"]
                    if os.path.isdir(detail_dir) else [])
    report_txt = read_text(os.path.join(O, "report.md"))

    # 可选检索日志进入 canonical 后，报告与 schema 必须同步；不能只留一份不可审计的 Markdown。
    search_log = corpus.get("search_log")
    search_report_path = os.path.join(O, "search-strategy.md")
    if search_log is not None:
        ck("file:search-strategy.md", os.path.exists(search_report_path))
        search_fails, search_warns = validate_search_log(search_log, len(papers))
        ck("search-log:schema", not search_fails, "; ".join(search_fails[:8]))
        warn("search-log:quality", not search_warns, "; ".join(search_warns[:8]))
        search_report = read_text(search_report_path) if os.path.exists(search_report_path) else ""
        required_search_sections = ("## 检索式", "## 去重方法", "## 文献流（PRISMA 式计数）",
                                    "## 排除原因", "## 验证门结果（存在性核验）")
        missing_search_sections = [section for section in required_search_sections
                                   if section not in search_report]
        ck("search-log:report-sections", not missing_search_sections,
           f"检索报告缺章节: {missing_search_sections}")
    else:
        ck("search-log:no-stale-report", not os.path.exists(search_report_path),
           "corpus.search_log 未提供但目录残留 search-strategy.md")

    # 2) 计数一致: verdict.confirmed == corpus == bib == obsidian notes
    n = len(conf)
    bib_entries = re.findall(r"^@\w+\{([^,]+),", bib, re.M)
    ck("count:corpus==confirmed", len(papers) == n, f"{len(papers)} vs {n}")
    ck("count:bib==confirmed", len(bib_entries) == n, f"{len(bib_entries)} vs {n}")
    ck("count:obsidian==confirmed", len(notes) == n, f"{len(notes)} vs {n}")
    if layout_v2:
        ck("count:paper-details==confirmed", len(detail_notes) == n, f"{len(detail_notes)} vs {n}")
    # csl/enw 同样从 canonical 派生, 计数须一致(杜绝某个导出漏条)
    try:
        csl_n = len(read_json(os.path.join(O, "verified.csl.json")))
        ck("count:csl==confirmed", csl_n == n, f"{csl_n} vs {n}")
    except Exception as e:
        ck("count:csl==confirmed", False, f"读 csl 失败: {e}")
    enw_n = read_text(os.path.join(O, "verified.enw")).count("%0 ")
    ck("count:enw==confirmed", enw_n == n, f"{enw_n} vs {n}")

    # 3) citekey 全 ASCII
    nonascii = [k for k in bib_entries if not k.isascii()]
    ck("bib:citekey-ascii", not nonascii, f"non-ascii: {nonascii}")

    # 4) bib 作者用 ' and ' 分隔, 不含 'et al'
    auth_fields = re.findall(r"author = \{([^}]*)\}", bib)
    bad_auth = [x for x in auth_fields if ("et al" in x.lower()) or ("," in x and " and " not in x and x.strip() != "Unknown")]
    ck("bib:author-and-separated", not bad_auth, f"bad: {bad_auth[:2]}")

    # 5) year 一致: corpus vs bib (按 slug/citekey)
    cy = {p["slug"].lower(): p.get("year") for p in papers}
    drift = []
    for m in re.finditer(r"@\w+\{([^,]+),(.*?)\n\}", bib, re.S):
        key, body = m.group(1), m.group(2)
        ym = re.search(r"year = \{(\d+)\}", body)
        if ym and key in cy and cy[key] is not None and int(ym.group(1)) != int(cy[key]):
            drift.append(f"{key}: bib {ym.group(1)} vs corpus {cy[key]}")
    ck("consistency:year corpus==bib", not drift, "; ".join(drift))

    # 6) 完整标题未截断: 每篇 corpus title 完整出现在 report
    missing = [p["slug"] for p in papers if p["title"] not in report_txt]
    ck("report:full-titles-present", not missing, f"truncated/missing: {missing}")

    # 7) 每篇 corpus 带 code_repo 字段
    nocode = [p["slug"] for p in papers if "code_repo" not in p]
    ck("corpus:code_repo-field", not nocode, f"missing: {nocode}")

    # 8) 谱系诚实: 默认导出不得出现任何无 evidence 的方法谱系关系标记
    LINEAGE = re.compile(r"(builds-on|improves|baseline-of|extends|influenced-by)\s*::")
    bad_lineage = []
    for f in notes:
        t = read_text(os.path.join(O, "obsidian", f))
        if LINEAGE.search(t):
            bad_lineage.append(f)
    ck("honesty:no-evidenceless-lineage", not bad_lineage, f"{bad_lineage[:3]}")

    # 9) needs-review/rejected 文件计数 == verdict
    for tier, fn in (("review", "needs-review.md"), ("rejected", "rejected.md")):
        want = len(v.get(tier, []))
        txt = read_text(os.path.join(O, fn))
        hm = re.search(r"\((\d+)\)", txt.splitlines()[0]) if txt.strip() else None
        got = int(hm.group(1)) if hm else -1
        ck(f"count:{fn}==verdict.{tier}", got == want, f"header {got} vs verdict {want}")

    # 10) report 头部含 confirmed/review/rejected 三档计数
    head = "\n".join(report_txt.splitlines()[:6])
    ck("report:three-tier-counts",
       all(k in head for k in ("confirmed", "review", "rejected")),
       "报告头缺三档计数")

    # 11) 每篇 Obsidian 笔记含完整总结骨架
    note_texts = {f: read_text(os.path.join(O, "obsidian", f)) for f in notes}
    no_summary = [f for f in notes if "## 论文总结" not in note_texts[f]]
    ck("obsidian:has-summary", not no_summary, f"缺总结: {no_summary[:3]}")
    no_source = [f for f in notes if "## 来源证据" not in note_texts[f]]
    ck("obsidian:has-summary-provenance", not no_source, f"缺来源证据: {no_source[:3]}")

    # 11b) v2 项目目录: manifest、逐篇深读和双向导航一致
    if layout_v2:
        project_path = os.path.join(O, "project.json")
        try:
            project = read_json(project_path)
            ck("project:schema-version", project.get("output_schema_version") == 2,
               f"got {project.get('output_schema_version')}")
            ck("project:paper-count", project.get("paper_count") == n,
               f"{project.get('paper_count')} vs {n}")
            expected_paths = {
                "overview": "report.md",
                "paper_index": "papers/_index.md",
                "paper_notes": "papers",
                "obsidian_index": "obsidian/_MOC.md",
            }
            drift = [f"{key}={project.get(key)}" for key, value in expected_paths.items()
                     if project.get(key) != value]
            ck("project:entrypoints", not drift, f"入口漂移: {drift}")
        except Exception as exc:
            ck("project:manifest-readable", False, f"读取 project.json 失败: {exc}")
        detail_texts = {f: read_text(os.path.join(detail_dir, f)) for f in detail_notes}
        missing_detail = [p["slug"] for p in papers if p["slug"] + ".md" not in detail_texts]
        ck("papers:one-detail-per-paper", not missing_detail, f"缺逐篇笔记: {missing_detail[:3]}")
        no_detail_summary = [f for f, text in detail_texts.items() if "## 论文总结" not in text]
        ck("papers:has-detailed-summary", not no_detail_summary, f"缺论文总结: {no_detail_summary[:3]}")
        no_backlink = [f for f, text in detail_texts.items() if "[返回项目总览](../report.md)" not in text]
        ck("papers:back-to-overview", not no_backlink, f"缺返回总览链接: {no_backlink[:3]}")
        paper_index_path = os.path.join(detail_dir, "_index.md")
        paper_index = read_text(paper_index_path) if os.path.exists(paper_index_path) else ""
        missing_index_links = [p["slug"] for p in papers
                               if f"]({p['slug']}.md)" not in paper_index]
        ck("papers:index-links-all-details", not missing_index_links,
           f"逐篇索引漏链接: {missing_index_links[:3]}")
        missing_links = [p["slug"] for p in papers
                         if f"papers/{p['slug']}.md" not in report_txt]
        ck("report:links-to-paper-details", not missing_links, f"缺详读链接: {missing_links[:3]}")

    # 12) MOC 不硬截断: 每篇完整 title 出现在 _MOC.md
    moc = read_text(os.path.join(O, "obsidian", "_MOC.md"))
    moc_trunc = [p["slug"] for p in papers if p["title"] not in moc]
    ck("moc:no-truncated-titles", not moc_trunc, f"标题被截断/缺失: {moc_trunc[:3]}")

    # 13) 代码可得性小节存在
    ck("report:code-availability-section", "## 代码可得性" in report_txt, "报告缺代码可得性小节")

    # 14) 各模式招牌产物校验
    slugs_all = {p["slug"] for p in papers}
    if a.mode == "landscape":
        for sec in ("## 必读种子", "## Taxonomy", "## SOTA"):
            ck(f"landscape:has {sec}", sec in report_txt, f"landscape 缺章节 {sec}")
    elif a.mode == "positioning":
        pos = corpus.get("positioning")
        ck("positioning:section-present", "## 论文定位" in report_txt and bool(pos),
           "positioning 模式缺 --positioning 输入/章节")
        if pos:
            ref = [n.get("slug") for n in (pos.get("neighbors") or [])] \
                + [b.get("slug") for b in (pos.get("baselines") or [])] \
                + [m.get("slug") for m in (pos.get("must_cite") or [])]
            bad = [s for s in ref if s and s not in slugs_all]
            ck("positioning:slugs-confirmed", not bad, f"引用非 confirmed slug: {bad[:3]}")
    elif a.mode == "seed":
        cir = corpus.get("circles")
        ck("seed:circles-present", "## 同心圆相关工作" in report_txt and bool(cir),
           "seed 模式缺 --circles 输入/章节")
        if cir:
            ref = [it.get("slug") for ring in ("core", "adjacent", "peripheral")
                   for it in (cir.get(ring) or [])]
            bad = [s for s in ref if s and s not in slugs_all]
            ck("seed:slugs-confirmed", not bad, f"圈层引用非 confirmed slug: {bad[:3]}")
    elif a.mode == "tracking":
        ck("tracking:digest-present", "## 本次新增" in report_txt,
           "tracking 模式缺 digest(用 --merge-corpus 累积并生成本次新增段)")

    # 15) schema 强校验: taxonomy/sota/seeds/code
    slugs = {p["slug"] for p in papers}
    tax, sota, seeds = corpus.get("taxonomy"), corpus.get("sota"), corpus.get("seeds")
    if tax:
        bad_mem = [m for fam in tax for m in fam.get("members", []) if m not in slugs]
        ck("schema:taxonomy-members-confirmed", not bad_mem, f"非 confirmed slug: {bad_mem[:3]}")
        no_ev = [fam.get("family") for fam in tax if not fam.get("evidence")]
        ck("schema:taxonomy-has-evidence", not no_ev, f"缺 evidence: {no_ev[:3]}")
    if sota is not None:
        sota_issues = audit_sota_records(sota, slugs)
        ck("schema:sota-shape", not sota_issues["shape"], "; ".join(sota_issues["shape"][:3]))
        ck("schema:sota-slugs-confirmed", not sota_issues["slug"], "; ".join(sota_issues["slug"][:3]))
        ck("schema:sota-kind-valid", not sota_issues["kind"], "; ".join(sota_issues["kind"][:3]))
        ck("schema:sota-has-evidence-source", not sota_issues["provenance"],
           "; ".join(sota_issues["provenance"][:3]))
        ck("schema:sota-quantitative-traceable", not sota_issues["quantitative"],
           "; ".join(sota_issues["quantitative"][:3]))
    if seeds is not None:
        seed_fails, off = audit_seed_records(seeds, slugs)
        ck("schema:seeds-slugs-confirmed", not seed_fails, "; ".join(seed_fails[:3]))
        warn("schema:seeds-role-in-whitelist", not off, f"白名单外(允许但提示): {off[:3]}")
    code_bad = [p["slug"] for p in papers if p["code_repo"] != "none-found"
                and not ((p.get("code_meta") or {}).get("source") and (p.get("code_meta") or {}).get("evidence"))]
    ck("schema:code-has-source-evidence", not code_bad, f"code 缺 source/evidence: {code_bad[:3]}")

    # 16) summaries v2: canonical、阅读深度、逐条证据和渲染结构一致
    ck("schema:summary-schema-version", corpus.get("summary_schema_version") == 2,
       f"got {corpus.get('summary_schema_version')}")
    summary_fails, summary_warns = [], []
    missing_summary = [p.get("slug") for p in papers if "paper_summary" not in p]
    for p in papers:
        sf, sw = validate_paper_summary(p.get("paper_summary"), p.get("slug", "?"))
        summary_fails.extend(sf)
        summary_warns.extend(sw)
        summary = p.get("paper_summary") or {}
        if summary.get("status") == "structured":
            note_path = os.path.join(O, "obsidian", p["slug"] + ".md")
            note = read_text(note_path) if os.path.exists(note_path) else ""
            # 每篇都保留完整三遍骨架；未达到的深度必须明确标为“未进入”。
            required_sections = ["### 第一遍：筛选与五问",
                                 "### 第二遍：方法、主张与证据",
                                 "### 第三遍：Reviewer 复核"]
            if summary.get("read_depth") in {"pass2", "pass3"}:
                required_sections += ["### 图表/实验审读", "### 局限与待解问题"]
            missing_sections = [section for section in required_sections if section not in note]
            if missing_sections:
                summary_fails.append(f"{p['slug']}: Obsidian 缺 {', '.join(missing_sections)}")
            expected_unentered = {"pass1": 2, "pass2": 1, "pass3": 0}.get(summary.get("read_depth"))
            if expected_unentered is not None and note.count("> 状态: 未进入") != expected_unentered:
                summary_fails.append(
                    f"{p['slug']}: Obsidian 未进入标记应为 {expected_unentered} 个，"
                    f"实际 {note.count('> 状态: 未进入')} 个"
                )
            if layout_v2:
                detail_path = os.path.join(O, "papers", p["slug"] + ".md")
                detail = read_text(detail_path) if os.path.exists(detail_path) else ""
                missing_detail_sections = [section for section in required_sections if section not in detail]
                if missing_detail_sections:
                    summary_fails.append(f"{p['slug']}: 逐篇详读缺 {', '.join(missing_detail_sections)}")
                if expected_unentered is not None and detail.count("> 状态: 未进入") != expected_unentered:
                    summary_fails.append(
                        f"{p['slug']}: 逐篇详读未进入标记应为 {expected_unentered} 个，"
                        f"实际 {detail.count('> 状态: 未进入')} 个"
                    )
    ck("schema:paper-summary-present", not missing_summary, f"缺 paper_summary: {missing_summary[:3]}")
    non_structured = [
        f"{p.get('slug', '?')}({(p.get('paper_summary') or {}).get('status', 'missing')})"
        for p in papers
        if (p.get("paper_summary") or {}).get("status") != "structured"
    ]
    # 正式调研交付必须完成 summaries v2。tracking 允许沿用历史 corpus，默认模式
    # 也保留兼容读取能力，但两者都要显式提示，不能把单段摘要冒充三遍阅读。
    strict_summary_mode = a.mode in {"landscape", "positioning", "seed"}
    if strict_summary_mode:
        ck("schema:all-summaries-structured", not non_structured,
           f"{len(non_structured)} 篇未完成 summaries v2: {non_structured[:8]}")
    else:
        warn("schema:all-summaries-structured", not non_structured,
             f"{len(non_structured)} 篇未完成 summaries v2: {non_structured[:8]}")
    ck("schema:paper-summary-contract", not summary_fails, "; ".join(summary_fails[:5]))
    warn("summary:depth-appropriate-length", not summary_warns, "; ".join(summary_warns[:5]))

    # 正式交付的 confirmed 至少第二遍；核心/必读/SOTA/直接竞品至少第三遍。
    # 原文确实不可得时允许降级，但必须留下结构化 depth_exception，且只能 WARN 通过。
    depth_gate_fails, depth_exceptions = audit_formal_read_depth(corpus)
    if strict_summary_mode:
        ck("summary:formal-depth-gate", not depth_gate_fails, "; ".join(depth_gate_fails[:8]))
    else:
        warn("summary:formal-depth-gate", not depth_gate_fails, "; ".join(depth_gate_fails[:8]))
    warn("summary:depth-exceptions", not depth_exceptions,
         f"{len(depth_exceptions)} 篇因原文不可得降级: {depth_exceptions[:8]}")

    depth_counts = {depth: 0 for depth in SUMMARY_DEPTHS}
    for p in papers:
        depth = (p.get("paper_summary") or {}).get("read_depth")
        if depth in depth_counts:
            depth_counts[depth] += 1
    coverage_line = (f"**覆盖计数**：pass3={depth_counts['pass3']} · "
                     f"pass2={depth_counts['pass2']} · pass1={depth_counts['pass1']}")
    ck("report:reading-coverage", "## 阅读覆盖与证据缺口" in report_txt and coverage_line in report_txt,
       f"缺章节或计数不一致，期望: {coverage_line}")
    structured_n = sum(1 for p in papers if (p.get("paper_summary") or {}).get("status") == "structured")
    ck("report:structured-summary-rendered",
       report_txt.count("**精炼总结**") >= structured_n,
       f"report cards {report_txt.count('**精炼总结**')} vs structured {structured_n}")

    # 17) 可信度: 撤稿论文必须在报告里显式告警(存在性合法, 但不能静默当 baseline)
    retracted = [p["slug"] for p in papers if (p.get("trust") or {}).get("is_retracted")]
    if retracted:
        ck("trust:retraction-surfaced", "撤稿" in report_txt,
           f"confirmed 含撤稿但报告未告警: {retracted}")
        warn("trust:retracted-in-confirmed", False,
             f"confirmed 含撤稿(已确认存在, 选 baseline 须排除): {retracted}")
    # 18) trust 字段齐备(build_outputs 应给每篇算出可信度层)
    notrust = [p["slug"] for p in papers if "trust" not in p]
    ck("corpus:trust-field", not notrust, f"缺 trust: {notrust[:3]}")
    trust_mismatches = trust_override_inconsistencies(papers)
    ck("trust:manual-type-consistent", not trust_mismatches,
       f"技术报告类型与 trust 口径冲突: {trust_mismatches[:5]}")

    # 19) 去 AI 味 + survey 引用硬校验(见 references/voice.md)
    try:
        from check_voice import scan_ai_tells, extract_cites
        tells = scan_ai_tells(report_txt, "report.md")
        warn("voice:report-ai-tells", not tells,
             "; ".join(f"{t['hit']}×{t['count']}" for t in tells[:4]) or "")
        survey_p = os.path.join(O, "survey-draft.md")
        if os.path.exists(survey_p):
            survey = read_text(survey_p)
            keys = {k.lower() for k in bib_entries}
            unresolved = [k for k in extract_cites(survey) if k not in keys]
            ck("voice:survey-cites-resolve", not unresolved,
               f"survey \\cite 未命中 verified.bib(疑似未核引用): {sorted(set(unresolved))[:3]}")
            stells = scan_ai_tells(survey, "survey-draft.md")
            warn("voice:survey-ai-tells", not stells,
                 "; ".join(f"{t['hit']}×{t['count']}" for t in stells[:4]) or "")
    except Exception as e:
        warn("voice:check-skipped", False, f"check_voice 未运行: {type(e).__name__}")

    report(checks, fails)
    sys.exit(1 if fails else 0)


def report(checks, fails):
    nwarn = 0
    for name, status, detail in checks:
        if status == "WARN":
            nwarn += 1
        print(f"  [{status}] {name}" + (f"  ({detail})" if detail and status != "PASS" else ""))
    tail = f" ({nwarn} WARN)" if nwarn else ""
    print(f"\n{'ALL PASS' + tail if not fails else f'{len(fails)} FAILED: ' + ', '.join(fails) + tail}")


if __name__ == "__main__":
    main()
