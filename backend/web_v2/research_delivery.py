"""Owner-only Scientist project export; never include worker control directories."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import tempfile
import zipfile
import stat

from agent.rsi.artifacts.contract import selected_deliveries

from utils.scoped_files import open_file

EXCLUDED = {'.git', '.env', '__pycache__', 'node_modules', '.venv', 'venv', 'logs', 'tmp', 'cache'}


PROJECT_FILE_COUNT_LIMIT = 10000
PROJECT_PREVIEW_LIMIT = 200


def project_files(workspace, *, limit=PROJECT_FILE_COUNT_LIMIT):
    workspace = Path(workspace)
    if not workspace.is_dir() or workspace.is_symlink():
        return []
    result = []
    # Do not follow symlink directories, including links introduced by code.
    import os
    for base, dirs, files in os.walk(workspace, followlinks=False):
        dirs[:] = sorted(d for d in dirs if not d.startswith('.') and d not in EXCLUDED
                         and not (Path(base) / d).is_symlink())
        for name in sorted(files):
            path = Path(base) / name
            if name.startswith('.') or name.lower().startswith(('credential', 'service.key')) or path.is_symlink():
                continue
            if path.is_file():
                result.append(path.relative_to(workspace).as_posix())
            if len(result) >= limit:
                return result
    return result


def project_summary(folder, state):
    names = project_files(Path(folder) / 'workspace', limit=PROJECT_FILE_COUNT_LIMIT + 1)
    return {'file_count': len(names), 'available': True, 'status': state['status'],
            'selected_deliveries': selected_deliveries(state.get('progress', {}).get('deliveries', [])),
            'research_completed': bool(state.get('progress', {}).get('research_completed')),
            'files': names[:PROJECT_PREVIEW_LIMIT], 'truncated': len(names) > PROJECT_PREVIEW_LIMIT,
            'file_count_is_exact': len(names) <= PROJECT_FILE_COUNT_LIMIT}


def latest_sc_review(state, folder):
    """Read the independent role's verdict for the latest recorded iteration."""
    cycles = state.get("cycles") or []
    index = cycles[-1].get("index") if cycles else None
    if folder is None or type(index) is not int or index < 0:
        return None
    try:
        with open_file(folder, f"episodes/cycle_{index:03d}/review.json", max_bytes=1024 * 1024) as stream:
            raw = json.load(stream)
        if not isinstance(raw, dict):
            return None
        # Model and study reviews also carry scientific evidence. Expose just
        # the shared, validated verdict fields in the UI and portable status.
        from agent.harness.native_expert_team import critic_decision
        review = critic_decision(json.dumps({key: raw[key] for key in ("decision", "summary", "issues")}, ensure_ascii=False))
    except (OSError, ValueError, KeyError, RecursionError):
        return None
    return {"cycle": index + 1, **review}


def _rate_limited_role(folder, index):
    """Attribute only the final rejected physical request in the trusted episode ledger."""
    try:
        with open_file(folder, f"episodes/cycle_{index:03d}/model_requests.jsonl") as stream:
            size = stream.seek(0, 2)
            stream.seek(max(0, size - 65536))
            tail = stream.read(65536).splitlines()
        if size > 65536:
            tail = tail[1:]  # The first receipt may be partial.
        chain = []
        last_call = 0
        for line in tail:
            row = json.loads(line)
            if not isinstance(row, dict):
                return None
            event, call = row.get("event"), row.get("call")
            if event == "request":
                if type(call) is not int or call <= last_call:
                    return None
                last_call, chain = call, [row]
            elif event in ("upstream_rejection", "response"):
                if type(call) is not int or call != last_call or len(chain) >= 3:
                    chain = []
                elif chain:
                    chain.append(row)
    except (OSError, ValueError, RecursionError):
        return None
    if len(chain) == 3:
        request, rejection, response = chain
        role = request.get("role_output")
        if (role in ("PI", "CB", "SC") and rejection["event"] == "upstream_rejection"
                and response["event"] == "response" and response.get("completed") is False
                and rejection.get("status") == response.get("status") == 429):
            return role
    return None


def model_stop_reason(state, folder=None):
    """Project the final cycle's host-recorded failure separately from its budget status."""
    cycles = state.get("cycles") or []
    if state["status"] not in {"budget_exhausted", "interrupted"} or not cycles:
        return None
    last = cycles[-1]
    index = last.get("index")
    events = state.get("events") or []
    if not events or type(index) is not int or index < 0:
        return None
    event = events[-1]
    if event.get("event") != "model_service_unavailable" or event.get("index") != index:
        return None
    http = event.get("http_status")
    from agent.harness.model_availability import model_service_failure
    issue = model_service_failure(http, ("quota",) if event.get("code") == "quota" else ())
    if not issue or issue["code"] != event.get("code"):
        return None
    goal = state["definition"]["goal"]
    usage = {"max_cycles": len(cycles), **state.get("usage", {})}
    limits = [key for key in ("max_cycles", "model_calls", "tool_calls", "wall_seconds")
              if key in goal and key in usage and usage[key] >= goal[key]]
    # A past cycle's verdict may still be present in progress when a later cycle stops.
    review = latest_sc_review(state, folder) is not None if folder is not None else None
    reason = {"source": "model_gateway", "code": issue["code"], "http_status": http, "cycle": index + 1,
              "limits_reached": limits, "sc_review_recorded": review}
    if http == 429 and folder is not None:
        role = _rate_limited_role(folder, index)
        if role:
            reason["role"] = role
    return reason


_LIMIT_NAMES = {"max_cycles": "iterations", "model_calls": "model requests",
                "tool_calls": "tool calls", "wall_seconds": "elapsed time"}


def model_stop_text(reason):
    cause = {"quota": "Model provider quota exhausted", "authentication": "Model provider authentication failed",
             "access": "Model provider denied access", "rate_limit": "Model provider rate limit",
             "configuration": "Model provider route unavailable"}[reason["code"]]
    parts = [f'{cause} (HTTP {reason["http_status"]}) in iteration {reason["cycle"]}.']
    if role := reason.get("role"):
        parts.append(f"The {role} request was rate-limited.")
    if reason["sc_review_recorded"] is False:
        parts.append("SC review was not completed for this iteration.")
    if reason["limits_reached"]:
        parts.append("Run limits reached: " + ", ".join(_LIMIT_NAMES[key] for key in reason["limits_reached"]) + ".")
    return " ".join(parts)


def report(state, folder=None):
    stop = model_stop_reason(state, folder)
    progress = state.get('progress', {})
    goal = state['definition']['goal']
    checks = (state.get('assessment') or {}).get('criteria') or {}
    if checks:
        passed = sum(isinstance(check, dict) and check.get('passed') is True for check in checks.values())
        assessment = f'Host assessment: {passed}/{len(checks)} recorded criteria passed.'
    else:
        assessment = 'No host assessment is recorded.'
    completion = progress.get('research_completed')
    steps = (progress.get('plan') or {}).get('steps', [])
    lines = ['# Research report', '', '## Objective', '', goal['objective'], '',
             '## Current outcome', '', *([model_stop_text(stop), ''] if stop else []),
             f"Run status: **{state['status']}**.",
             {True: 'Research tracker: complete.', False: 'Research tracker: incomplete.'}.get(
                 completion, 'Research completion was not recorded.'),
             assessment, '']
    sc = latest_sc_review(state, folder)
    if sc:
        outcome = "Revision requested" if sc["decision"] == "needs_revision" else "Ready for host validation"
        lines += [f"## Independent SC review (iteration {sc['cycle']})", "", outcome, "",
                   *["    " + line for line in sc["summary"].splitlines()]]
        for issue in sc["issues"]:
            lines += ["", *["    " + line for line in issue.splitlines()]]
        lines.append("")
    lines += ["## Research plan", ""]
    if steps:
        completed = sum(step.get('status') == 'completed' for step in steps)
        lines += [f'{completed}/{len(steps)} plan steps marked complete.', '']
    for step in steps:
        lines += [f"- [{'x' if step.get('status') == 'completed' else ' '}] {step['title']}",
                  f"  Acceptance: {step['acceptance']}"]
    lines += ['', '## Experiments and revisions', '']
    notes = [('Latest role review', (progress.get('last_review') or {}).get('summary'))]
    for cycle in state.get('cycles', []):
        label = f"Iteration {cycle['index'] + 1}"
        lines += [f"- {label}: {cycle.get('status', 'unknown')}"]
        if not (stop and cycle['index'] + 1 == stop['cycle'] and cycle.get('summary') == (cycle.get('execution_blocker') or {}).get('message')):
            notes.append((label, cycle.get('summary')))
    if any(summary for _, summary in notes):
        lines += ['', '## Role notes (unverified)', '']
        for label, summary in notes:
            if summary:
                lines += [label, '', *['    ' + line for line in summary.splitlines()], '']
    lines += ['', '## Model and tool admission', '']
    reviews = progress.get('publication_reviews') or []
    if not reviews:
        lines += ['No independently approved model or tool is evidenced in this export.', '']
    for item in reviews:
        lines += [f"### {item.get('name', 'Candidate')} — {item.get('status', 'pending')}", '',
                  item.get('summary', ''), *['- ' + str(issue) for issue in item.get('issues', [])], '']
    lines += ['## Open questions and limitations', '']
    lines += ['- ' + str(q) for q in progress.get('questions', [])]
    if progress.get('delivery_pending'):
        lines += [str(progress['delivery_pending'])]
    lines += ['', 'This report describes saved evidence, including incomplete work. A downloadable project does not itself mean the research or public model admission passed.', '']
    return '\n'.join(lines)


def export_project(folder, state, *, include_working_files=False):
    """Export selected reviewed releases; full working files are an explicit option."""
    folder = Path(folder)
    workspace = folder / 'workspace'
    archive = tempfile.SpooledTemporaryFile(max_size=8 * 1024 * 1024)
    checksums = {}
    progress = state.get('progress', {})
    deliveries = selected_deliveries(progress.get('deliveries', []))
    stop = model_stop_reason(state, folder)
    try:
        with zipfile.ZipFile(archive, 'w', zipfile.ZIP_DEFLATED, allowZip64=True) as out:
            def write(name, content):
                data = content.encode('utf-8') if isinstance(content, str) else content
                out.writestr(name, data)
                checksums[name] = hashlib.sha256(data).hexdigest()

            write('README.md', '# Scientist research project\n\n' + state['definition']['goal']['objective'] + '\n\n'
                  '## Contents\n\n- `project/`: working files, included for drafts or when explicitly requested. Relative paths are preserved.\n'
                  '- `REPORT.md`: research outcome, iterations and outstanding limitations.\n'
                  '- `deliverables/`: selected reviewed models or methods, when available.\n'
                  '- `research/`: plan, recorded evaluation and admission evidence.\n'
                  '- `checksums.json`: SHA-256 for every exported file.\n\n'
                  '## Reproduce\n\nOpen a release in `deliverables/` and follow its README. A draft without admitted releases uses `project/`. '
                  'Use the supplied training, inference and test entry points. If these are absent, the project is incomplete; '
                  'the export does not invent execution commands or successful tests.\n\n'
                  f"Run status: **{state['status']}**. See REPORT.md before using any result.\n"
                  + (f"\n{model_stop_text(stop)}\n" if stop else ""))
            write('REPORT.md', report(state, folder))
            data = {'status': state['status'], 'objective': state['definition']['goal']['objective'],
                    'budget': state['definition']['goal'], 'usage': state.get('usage', {}),
                    'assessment': state.get('assessment'), 'research_completed': progress.get('research_completed', False)}
            sc = latest_sc_review(state, folder)
            if sc:
                data['sc_review'] = sc
            if stop:
                data['stop_reason'] = stop
            write('research/status.json', json.dumps(data, ensure_ascii=False, indent=2))
            for key in ['plan', 'development', 'publication_reviews', 'deliveries']:
                write(f'research/{key}.json', json.dumps(progress.get(key), ensure_ascii=False, indent=2))
            for delivery in deliveries:
                package = delivery.get('package') or delivery.get('model_package')
                expected = next((a['sha256'] for a in delivery.get('artifacts', []) if a['path'] == package), None)
                if not expected:
                    raise ValueError('Selected release has no verified package')
                with open_file(workspace, package) as source:
                    checksum = hashlib.file_digest(source, 'sha256').hexdigest()
                    if checksum != expected:
                        raise ValueError('Selected release package changed')
                    source.seek(0)
                    with zipfile.ZipFile(source) as release:
                        members = release.infolist()
                        if len(members) > 10000 or sum(m.file_size for m in members) > 1024**3:
                            raise ValueError('Selected release exceeds the export budget')
                        seen = set()
                        for member in members:
                            from utils.scoped_files import parts
                            segments = parts(member.filename.rstrip('/'))
                            if member.filename in seen or any(p in EXCLUDED or p.startswith('.') for p in segments) or stat.S_ISLNK(member.external_attr >> 16):
                                raise ValueError('Selected release contains an unsafe member')
                            seen.add(member.filename)
                            if member.is_dir():
                                continue
                            name = 'deliverables/' + delivery['candidate_id'][:16] + '/' + member.filename
                            checksum = hashlib.sha256()
                            with release.open(member) as src, out.open(name, 'w', force_zip64=True) as dest:
                                while chunk := src.read(1024 * 1024):
                                    dest.write(chunk); checksum.update(chunk)
                            checksums[name] = checksum.hexdigest()
            if include_working_files or not deliveries:
                names = project_files(workspace, limit=PROJECT_FILE_COUNT_LIMIT + 1)
                if len(names) > PROJECT_FILE_COUNT_LIMIT:
                    raise ValueError('Too many files for one project export')
                for name in names:
                    if name.startswith('deliveries/'):
                        continue  # Reviewed releases are already expanded above.
                    digest = hashlib.sha256()
                    with open_file(workspace, name) as source:
                        with out.open('project/' + name, 'w', force_zip64=True) as target:
                            while chunk := source.read(1024 * 1024):
                                digest.update(chunk)
                                target.write(chunk)
                    checksums['project/' + name] = digest.hexdigest()
            write('checksums.json', json.dumps(dict(checksums), indent=2))
        archive.seek(0)
        return archive
    except BaseException:
        archive.close()
        raise
