"""Portable Researcher dossiers built only from an owner-checked report."""
import hashlib
import json
import re
import tempfile
import zipfile

MAX_ENTRY_BYTES = 16 * 1024 * 1024
MAX_TOTAL_BYTES = 64 * 1024 * 1024


def _dossier_readme(report, lang, chapters, files):
    """Build an offline guide from the reconciled report and archive-owned paths."""
    from .research_documents import report_status_markdown, source_review_required

    def tr(en, zh):
        return zh if lang == "zh" else en

    paths = [entry["path"] for entry in files]
    lines = [
        tr("# Protein research dossier", "# 蛋白质研究材料包"), "",
        tr("[Read the report](report.md) · [Study details](overview.json) · [Files and SHA-256 checksums](manifest.json)",
           "[阅读报告](report.md) · [研究信息](overview.json) · [文件与 SHA-256 校验值](manifest.json)"), "",
    ]
    notice = report_status_markdown("", report, lang).strip()
    if notice:
        lines.extend([notice, ""])
    elif report.get("status") == "completed":
        lines.extend([tr("**Report complete**", "**报告已完成**"), ""])

    if chapters:
        total = len(chapters)
        count = report["completed_chapters"]
        lines.extend([tr(f"## Chapter progress ({count}/{total} included)",
                         f"## 章节进度（已收录 {count}/{total}）"), "",
                      tr("[Chapter index and checks](chapters/index.json)",
                         "[章节目录与核对记录](chapters/index.json)"), ""])
        for number, chapter in enumerate(chapters, 1):
            # Never render arbitrary Markdown, source IDs or user-supplied paths in navigation.
            title = chapter.get("title")
            if not isinstance(title, str) or not re.fullmatch(r"[\w &(),，、-]{1,140}", title):
                title = tr(f"Chapter {number}", f"第 {number} 章")
            status = tr("Included", "已收录") if chapter["status"] == "completed" else tr("Incomplete", "未完成")
            row = f"- [{title}]({chapter['file']}) · {status}"
            if chapter["unaccepted_draft"]:
                row += f" · [{tr('Unaccepted draft', '未收录草稿')}]({chapter['unaccepted_draft']})"
            history = f"drafts/chapters/{number:02d}/index.json"
            if history in paths:
                row += f" · [{tr('Draft history', '历次草稿')}]({history})"
            lines.append(row)
        lines.append("")

    if source_review_required(report) or report.get("review"):
        if report.get("review") and "drafts/editor.md" not in paths:
            lines.append(tr("The report includes the integrated assessment.", "报告已收录综合评述。"))
        elif "drafts/editor.md" in paths:
            lines.append(tr("The [assessment draft](drafts/editor.md) awaits review or revision.",
                            "[综合评述草稿](drafts/editor.md)尚待审核或修订。"))
        else:
            lines.append(tr("The integrated assessment is incomplete.", "综合评述尚未完成。"))
        if "drafts/editor/index.json" in paths:
            lines.append(tr("[Earlier assessment drafts](drafts/editor/index.json)",
                            "[历次综合评述草稿](drafts/editor/index.json)"))
        lines.append("")

    sources = report.get("sources", [])
    lines.extend([tr("## Evidence and gaps", "## 证据与缺口"), "",
                  tr(f"- [Source records](references.json) · {len(sources)}",
                     f"- [来源索引](references.json) · {len(sources)} 条记录")])
    if "verification/source-review.json" in paths:
        lines.append(tr("- [Review records](verification/source-review.json) · [Claims and passages](verification/claims.json)",
                        "- [审核记录](verification/source-review.json) · [结论与来源原文](verification/claims.json)"))
    elif source_review_required(report):
        lines.append(tr("- No source review was recorded.", "- 暂无来源审核记录。"))
    for path, label in (
        ("verification/previous-reviews.json", tr("Earlier chapter reviews", "历次章节审核")),
        ("verification/previous-editor-reviews.json", tr("Earlier assessment reviews", "历次综合评述审核")),
    ):
        if path in paths:
            lines.append(f"- [{label}]({path})")
    truncated = sum(isinstance(source.get("extraction"), dict) and source["extraction"].get("truncated") is True
                    for source in sources)
    if truncated:
        lines.append(tr(f"- Sources with truncated text · {truncated}", f"- 提取文本被截断的来源共 {truncated} 条"))
    steps = report.get("steps", [])
    if steps:
        empty = sum(step.get("status") == "empty" for step in steps)
        unfinished = sum(step.get("status") not in {"completed", "empty"} for step in steps)
        lines.append(tr(f"- [Recorded steps](overview.json) · {empty} empty · {unfinished} unfinished",
                        f"- [步骤记录](overview.json) · {empty} 项无结果 · {unfinished} 项未完成"))
    if report.get("collection_partial"):
        lines.append(tr("- Evidence collection is incomplete.", "- 证据收集尚未完成。"))
    if "predictions/index.json" in paths:
        included = sum(path.startswith("predictions/") and path.endswith(".csv") for path in paths)
        total = len(report["predictions"])
        lines.append(tr(f"- [Prediction file status](predictions/index.json) · {included}/{total} CSV files included",
                        f"- [预测文件状态](predictions/index.json) · 收录 {included}/{total} 个 CSV 文件"))
        lines.append(tr("  `worker_sha256` verifies the original bytes. `complete_saved_values` checks all saved values only.",
                        "  `worker_sha256` 表示文件字节与原始记录一致。`complete_saved_values` 仅核对全部已保存数值。"))
    for folder, label in (
        ("sources", tr("Source snapshots", "来源快照")),
        ("materials", tr("Extracted text", "附件提取文本")),
        ("analyses", tr("Analyses", "分析结果")),
        ("services", tr("Service records", "服务记录")),
        ("inputs", tr("Saved inputs", "保存的输入")),
        ("predictions", tr("Verified CSVs", "已核对的 CSV")),
    ):
        names = [p for p in paths if p.startswith(folder + "/") and p != "predictions/index.json"]
        if names:
            links = " · ".join(f"[{path.split('/')[-1]}]({path})" for path in names[:5])
            if len(names) > 5:
                links += " · " + tr("[All files](manifest.json)", "[完整清单](manifest.json)")
            lines.append(f"- {label} ({len(names)}) · {links}")

    lines.extend(["", tr("Source files record extraction limits. Original attachments remain in the conversation. "
                         "Review checks whether sources support the text. Experimental validation is separate.",
                         "来源文件注明提取范围，原始附件保留在对话中。审核检查原文能否支持报告中的结论，实验验证需另行开展。")])
    return "\n".join(lines) + "\n"


def build_dossier(report, inputs=None, prediction_files=None):
    """Return a seekable archive. Never follow paths or fetch URLs in evidence."""
    if not report.get("report"):
        raise ValueError("The report is not ready yet")
    from .research_documents import report_view
    lang = inputs.get("lang", "en") if inputs else "en"
    report = report_view(report, lang)
    target = tempfile.SpooledTemporaryFile(max_size=2 * 1024 * 1024, mode="w+b")
    files = []
    total = 0
    try:
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            def add(name, content):
                nonlocal total
                raw = content.encode("utf-8") if isinstance(content, str) else content
                if len(raw) > MAX_ENTRY_BYTES or total + len(raw) > MAX_TOTAL_BYTES:
                    raise ValueError("Report evidence exceeds the download size limit")
                total += len(raw)
                archive.writestr(name, raw)
                files.append({"path": name, "bytes": len(raw),
                              "sha256": hashlib.sha256(raw).hexdigest()})

            def data(name, value):
                add(name, json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False))

            from .research_documents import assemble, report_status_markdown
            body = assemble(report, lang) if report.get("workflow") == "specialist_research_v2" else report["report"]
            add("report.md", report_status_markdown(body, report, lang))
            from .research_documents import editor_audit, review_ready
            if report.get("review") and not review_ready(report, lang):
                add("drafts/editor.md", report["review"])
                data("drafts/editor-audit.json", editor_audit(report["review"], [s["id"] for s in report.get("sources", [])], lang))
            review_attempts = []
            for index, attempt in enumerate(report.get("review_attempts", []), 1):
                path = f"drafts/editor/attempt-{index:02d}.md"
                add(path, attempt.get("draft", ""))
                item = {k: v for k, v in attempt.items() if k not in {"draft", "raw_draft"}}
                item["path"] = path
                if "raw_draft" in attempt:
                    item["raw_path"] = f"drafts/editor/raw-{index:02d}.md"
                    add(item["raw_path"], attempt["raw_draft"])
                review_attempts.append(item)
            if review_attempts:
                data("drafts/editor/index.json", review_attempts)
            metadata = {k: report.get(k) for k in (
                "id", "job_number", "title", "created", "protein", "focus", "model_id",
                "reviewer_model_id", "reviewer_binding", "writer_binding", "model_route_history",
                "status", "partial", "completed_chapters", "minimum_chapters", "minimum_met", "analyses",
                "model_calls", "model_call_limit", "queries", "literature_queries", "input_snapshot", "evidence_review_required")}
            metadata["steps"] = [
                {k: step.get(k) for k in ("id", "status", "message")}
                for step in report.get("steps", [])
            ]
            data("overview.json", metadata)
            from .research_documents import chapter_ready, chapter_text
            index = []
            for i, chapter in enumerate(report.get("chapters", []), 1):
                name = f"chapters/{i:02d}.md"
                add(name, chapter_text(chapter, lang, report.get("sources", [])))
                draft_file = None
                if chapter.get("draft") and not chapter_ready(chapter, report.get("sources", [])):
                    draft_file = f"drafts/{i:02d}.md"
                    add(draft_file, chapter["draft"])
                attempts = []
                for attempt_number, attempt in enumerate(chapter.get("draft_history", []), 1):
                    path = f"drafts/chapters/{i:02d}/attempt-{attempt_number:02d}.md"
                    add(path, attempt.get("draft", ""))
                    attempts.append({k: v for k, v in attempt.items() if k != "draft"} | {"path": path})
                if attempts:
                    data(f"drafts/chapters/{i:02d}/index.json", attempts)
                index.append({**{k: chapter.get(k) for k in (
                    "id", "title", "status", "model_id", "attempts", "audit", "source_ids",
                    "literature_query", "web_query", "retrieval", "source_review", "draft_status")}, "file": name,
                    "unaccepted_draft": draft_file})
            data("chapters/index.json", index)
            if report.get("source_review"):
                data("verification/source-review.json", report["source_review"])
                data("verification/claims.json", list(report["source_review"].get("units", {}).values()))
            if report.get("source_review_history"):
                data("verification/previous-reviews.json", report["source_review_history"])
            if report.get("review_source_review_history"):
                data("verification/previous-editor-reviews.json", report["review_source_review_history"])

            references = []
            for i, source in enumerate(report.get("sources", []), 1):
                item = {k: source.get(k) for k in (
                    "id", "title", "url", "kind", "service", "evidence_level",
                    "retrieved", "text", "extraction", "sha256", "query_tool", "query_arguments")}
                name = f"sources/{i:03d}.json"
                data(name, item)
                references.append({k: item[k] for k in (
                    "id", "title", "url", "kind", "evidence_level")} | {"file": name})
                if source.get("kind") == "user_material":
                    add(f"materials/{i:03d}.txt", str(source.get("text") or ""))
            data("references.json", references)
            for i, section in enumerate(report.get("sections", []), 1):
                data(f"analyses/{i:03d}.json",
                     {k: section.get(k) for k in ("id", "title", "data", "text")})
            prediction_index = []
            analysis_files = {section.get("id"): f"analyses/{i:03d}.json"
                              for i, section in enumerate(report.get("sections", []), 1)}
            artifacts = {row.get("id"): row for row in prediction_files or []}
            for number, prediction in enumerate(report.get("predictions", []), 1):
                item = {k: prediction.get(k) for k in (
                    "id", "task", "model", "dataset", "tool", "status", "message",
                    "sequence_sha256", "job_number", "started", "finished", "evidence_level", "output_scale", "classification")}
                item["analysis_file"] = analysis_files.get("prediction_" + str(prediction.get("id")))
                artifact = artifacts.get(prediction.get("id"), {})
                item["artifact"] = {"status": "unverified", "reason": artifact.get("reason", "missing_receipt_binding")}
                if artifact.get("status") == "included":
                    raw = artifact.get("content")
                    if (not isinstance(raw, bytes) or len(raw) != artifact.get("bytes")
                            or hashlib.sha256(raw).hexdigest() != artifact.get("sha256")
                            or (prediction.get("output_scale") is not None
                                and artifact.get("output_scale") != prediction["output_scale"])):
                        raise ValueError("Prediction artifact changed before packaging")
                    # Archive paths are generated here, never taken from a tool result.
                    path = f"predictions/{number:03d}.csv"
                    add(path, raw)
                    item["artifact"] = {key: artifact.get(key) for key in ("status", "bytes", "sha256", "validation", "output_scale")}
                    item["artifact"]["file"] = path
                    item["output_scale"] = artifact.get("output_scale")
                prediction_index.append(item)
            if prediction_index:
                data("predictions/index.json", prediction_index)
            for i, service in enumerate(report.get("remote_services", []), 1):
                data(f"services/{i:03d}.json", {k: service.get(k) for k in (
                    "id", "status", "summary", "count", "query", "parameters",
                    "evidence_level", "url", "results", "hits", "data")})
            inputs = inputs or {}
            if inputs.get("sequence"):
                add("inputs/protein.fasta", ">query\n" + str(inputs["sequence"]) + "\n")
            if inputs.get("structure_pdb"):
                add("inputs/structure.pdb", str(inputs["structure_pdb"]))
            if report.get("input_snapshot"):
                data("inputs/metadata.json", {**report["input_snapshot"],
                     **{k: inputs.get(k) for k in ("origin", "accession", "pdb_id", "structure_chain",
                                                  "source_chain", "recorded_at", "protein")}})
                if isinstance(inputs.get("entry"), dict):
                    data("inputs/reference-uniprot.json", inputs["entry"])
            add("README.md", _dossier_readme(report, lang, index, files))
            manifest = {"schema": "venusfactory.research-dossier.v1", "report_id": report.get("id"),
                        "partial": bool(report.get("partial")), "files": files,
                        "predictions": [{"id": item["id"], **item["artifact"]} for item in prediction_index]}
            archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        target.seek(0)
        return target
    except BaseException:
        target.close()
        raise


def archive_chunks(handle):
    try:
        while chunk := handle.read(128 * 1024):
            yield chunk
    finally:
        handle.close()
