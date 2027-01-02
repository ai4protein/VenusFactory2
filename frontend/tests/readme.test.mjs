import { marked } from "marked";
import { matchPath } from "react-router-dom";
import ts from "typescript-compiler-api";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { updatedReadme } from "../scripts/sync-readme.mjs";

const root = new URL("../../", import.meta.url);
const read = name => readFileSync(new URL(name, root), "utf8").replaceAll("\r\n", "\n");
const editions = [["en", "README.md"], ["zh", "README_CN.md"]];

test("README catalog update preserves prose, line endings and rejected layouts", () => {
  const before = "Intro\r\n<!-- catalog:start -->";
  const after = "<!-- catalog:end -->\r\nConclusion\r\n";
  const draft = before + "\r\nstale\r\n" + after;
  const updated = updatedReadme(draft, "zh");
  assert.ok(updated.startsWith(before) && updated.endsWith(after));
  assert.doesNotMatch(updated, /stale|(?<!\r)\n/);
  assert.equal(updatedReadme(updated, "zh"), updated);
  for (const bad of [before, after, after + before, draft + draft, ""]) {
    assert.throws(() => updatedReadme(bad, "en"), /catalog:start/);
  }
});

test("both READMEs match the homepage catalog, local links and preprint", () => {
  const citation = read("docs/CITATION.md").match(/@\w+\{tan2026venusfactory2,[\s\S]*?\n\}/)[0];
  const commands = [];
  for (const [lang, name] of editions) {
    const text = read(name);
    assert.equal(text, updatedReadme(text, lang), name + " needs node frontend/scripts/sync-readme.mjs --write");
    assert.equal(text.match(/```bibtex\n([\s\S]+?)\n```/)[1], citation);
    commands.push(text.match(/```bash\n([\s\S]+?)\n```/)[1]);
    for (const [, path] of text.matchAll(/\]\(([^\s)]+)\)/g)) {
      if (/^(?:https?:|mailto:|#)/.test(path)) continue;
      assert.ok(existsSync(new URL(path, root)), name + " has a broken link to " + path);
    }
  }
  assert.equal(commands[0], commands[1]);
});

test("online balances have a visible settings path in both languages", () => {
  const sidebar = read("frontend/src/components/AppSidebar.tsx");
  const dialog = read("frontend/src/components/QuotaDialog.tsx");
  for (const [lang, name] of editions) {
    const title = lang === "zh" ? "额外额度（反馈）" : "Extra allowance (Feedback)";
    const settings = lang === "zh" ? "设置" : "Settings";
    const html = marked.parse(read(name));
    assert.ok(sidebar.includes(title) && dialog.includes(title), title);
    assert.ok(html.includes(`<strong>${settings} → ${title}</strong>`), name);
    // A closing bracket next to Chinese text can leave Markdown markers visible.
    assert.doesNotMatch(html.replace(/<code\b[^>]*>[\s\S]*?<\/code>/g, ""), /\*\*[^*\n]+\*\*/, name);
  }
  const manual = marked.parse(read("docs/online-access.md"));
  for (const button of ["Use a key", "Save key", "Remove saved key", "Request allowance", "Request by email"]) {
    assert.ok(dialog.includes(button) && manual.includes(`<strong>${button}</strong>`), button);
  }
});

test("README screenshots use the archived bytes and the matching language", () => {
  const { images } = JSON.parse(read("docs/images/manifest.json"));
  const manifest = new Map(images.map(entry => [entry.file, entry]));
  assert.equal(images.length, manifest.size);
  const included = new Set();
  for (const [lang, name] of editions) {
    for (const [, file] of read(name).matchAll(/!\[[^\]]+\]\(docs\/images\/([\w.-]+)\)/g)) {
      const info = manifest.get(file);
      assert.ok(info, file + " is missing from the capture manifest");
      assert.equal(file.endsWith("-zh.jpg"), lang === "zh", file);
      const bytes = readFileSync(new URL("docs/images/" + file, root));
      assert.equal(bytes.length, info.bytes);
      assert.equal(createHash("sha256").update(bytes).digest("hex"), info.sha256);
      included.add(file);
    }
  }
  assert.ok(included.size > 0);
  assert.deepEqual(included, new Set(manifest.keys()));
});

test("the Scientist study directory leads to every documented study folder", () => {
  const home = new URL("docs/rsi/", root);
  const documented = readdirSync(home, { withFileTypes: true })
    .filter(entry => entry.isDirectory() && readdirSync(new URL(entry.name + "/", home))
      .some(name => name.endsWith(".md")))
    .map(entry => entry.name)
    .sort();
  for (const name of ["README.md", "STUDIES.md"]) {
    const text = read("docs/rsi/" + name);
    for (const [, path] of text.matchAll(/\]\(([^\s)]+)\)/g)) {
      if (/^(?:https?:|mailto:|#)/.test(path)) continue;
      const target = new URL(path, home);
      assert.ok(existsSync(target), name + " has a broken link to " + path);
    }
  }
  const indexed = new Map();
  const tables = marked.lexer(read("docs/rsi/STUDIES.md")).filter(token => token.type === "table");
  for (const row of tables.flatMap(table => table.rows)) {
    const page = row[0].tokens.find(token => token.type === "link")?.href;
    assert.ok(page && page.includes("/"), "Every study row needs a local source");
    const folder = page.split("/")[0];
    assert.ok(!indexed.has(folder), "Duplicate study row for " + folder);
    assert.ok(row[1]?.text.trim(), "Missing finding or scope for " + folder);
    indexed.set(folder, row[1].text);
  }
  assert.deepEqual([...indexed.keys()].sort(), documented);
  for (const [, name] of editions) {
    assert.ok(read(name).includes("](docs/rsi/README.md)"), name + " needs the study guide");
    assert.ok(read(name).includes("](docs/rsi/STUDIES.md)"), name + " needs the study directory");
  }
});

test("English and Chinese README editions point to the same Scientist evidence", () => {
  const links = editions.map(([, name]) =>
    [...read(name).matchAll(/\]\((docs\/rsi\/[^)#]+\.md)\)/g)].map(match => match[1]).sort(),
  );
  assert.deepEqual(links[0], links[1]);
  const studies = read("docs/rsi/STUDIES.md");
  for (const path of links[0]) {
    if (path === "docs/rsi/README.md" || path === "docs/rsi/STUDIES.md") continue;
    assert.ok(studies.includes("](" + path.slice("docs/rsi/".length) + ")"), "Study index is missing " + path);
  }
});


test("the Scientist guide links methods, outcomes, stopped studies and offline checks", () => {
  const base = "docs/rsi/";
  const links = path => new Set([...read(path).matchAll(/\]\(([^)\s#]+)\)/g)].map(m => m[1]));
  const guide = read(base + "README.md");
  const index = links(base + "STUDIES.md");
  const fromGuide = links(base + "README.md");
  const available = [
    ["revision-transfer", "RESULTS.md", "SAMPLING.md", "ADMISSION.md"],
    ["assessment-changes", "RESULTS.md", "HYPOTHESES.md", "USAGE.md"],
    ["citation-refresh", "SAMPLE.md", "INTAKE.md", "INVENTORIES.md"],
    ["revision-alerts", "RESULTS.md", "ADMISSION.md", "FIRST.md"],
    ["evidence-availability", "RESULTS.md", "COMPARISONS.md", "USAGE.md"],
    ["deposit-coverage", "RESULTS.md", "TRANSFER.md", "SAMPLE_PLAN.md"],
  ];
  for (const [directory, summary, method, record] of available) {
    const finding = directory + "/" + summary;
    assert.ok(fromGuide.has(finding) && index.has(finding), "Missing study summary " + finding);
    const related = links(base + finding);
    for (const name of [method, record]) {
      const target = directory + "/" + name;
      assert.ok(related.has(name) || fromGuide.has(target), "No route to " + target);
      assert.ok(existsSync(new URL(base + target, root)), "Missing " + target);
    }
  }
  for (const check of ["audit_transfer", "audit_assessment", "audit_coverage", "audit_indexing", "audit_alerts"]) {
    const path = "scripts/rsi/evaluation/" + check + ".py";
    assert.ok(guide.includes("python -B -S " + path + "\n"), "Missing standard library command for " + check);
    assert.ok(fromGuide.has("../../" + path), "Missing source link for " + check);
    assert.ok(existsSync(new URL(path, root)), "Missing " + path);
  }
  const trace = "scripts/rsi/evaluation/trace_coverage.py";
  assert.ok(guide.includes("python -B -S " + trace + " supplements\n"), "Missing decision example");
  assert.ok(fromGuide.has("../../" + trace) && existsSync(new URL(trace, root)));
  for (const [, name] of editions) {
    const evidence = links(name);
    for (const target of ["RESULTS.md", "AFTER_G3.md", "CREDIT.md", "READBACK.md"]) {
      const path = "evidence-availability/" + target;
      assert.ok(evidence.has(base + path) && index.has(path), name + " needs " + path);
    }
  }
});

test("the publication table distinguishes tools with local access only", () => {
  for (const [lang, file] of editions) {
    const section = read(file).split("<!-- catalog:start -->")[1].split("<!-- catalog:end -->")[0];
    const rows = section.split("\n").filter(row => row.includes("kind=tool)"));
    assert.equal(rows.length, 1);
    const manual = "docs/manual/" + lang + "/settings.md";
    assert.ok(rows[0].includes("[VenusMine](" + manual + ")"));
    assert.match(rows[0], lang === "zh" ? /仅限本地/ : /local installation/);
    assert.ok(read(manual).includes("VenusMine"));
  }
});

test("study summaries reflect the published attempts and every decision criterion", () => {
  const base = "docs/rsi/";
  const guide = read(base + "README.md");
  const proof = (folder, file, checksum) => {
    const text = read(base + folder + "/" + file);
    if (checksum) assert.equal(createHash("sha256").update(text).digest("hex"), checksum, file);
    return JSON.parse(text);
  };
  const original = "evidence-availability";
  const deposit = "deposit-coverage";
  const completion = proof(original, "completion.lock");
  const usage = proof(original, "usage.json", completion.usage).aggregate;
  const recorded = proof(original, "statistics.lock");
  const primary = proof(original, "statistics.json", recorded.results["statistics.json"]);
  const checked = (label, groups, result) => {
    const values = ["learning", "decisions", "procedure"].map(key => {
      const { met, required } = result.families[key];
      return met + "/" + required;
    });
    const expected = "| " + [label, groups, ...values].join(" | ") + " |";
    assert.equal(guide.split("\n").filter(row => row === expected).length, 1, "Missing or stale " + expected);
  };
  const expectedCost = usage.valid + " / " + usage.n + " | " + usage.total.total_tokens.toLocaleString("en-US");
  assert.ok(guide.includes("| " + expectedCost + " |"), "Check the writing budget in the research guide");
  const [model] = Object.keys(usage.requested);
  const [effort] = Object.keys(usage.effort);
  assert.equal(usage.requested[model], usage.n);
  assert.equal(usage.effort[effort], usage.n);
  assert.ok(guide.includes("`" + model + "` with `" + effort + "` effort"));
  assert.deepEqual([usage.confirmed_model, usage.confirmed_effort, usage.missing.cost_usd], [0, 0, usage.n]);
  assert.match(guide, /No reply confirmed the model, effort\s+or price\./);
  checked("Europe PMC supplements", primary.tasks.supplements.groups, primary.tasks.supplements);
  checked("Europe PMC full text", primary.tasks.text.groups, primary.tasks.text);
  const plan = proof(deposit, "transfer.lock");
  assert.equal(plan.writing, completion.signature);
  assert.equal(plan.slots, 0);
  const report = proof(deposit, "statistics.lock");
  const { transfer } = proof(deposit, "statistics.json", report.files["statistics.json"]);
  checked("Crossref by journal", transfer.journals, transfer.analysis.journal);
  checked("Crossref by member", transfer.sizes.length, transfer.analysis.member);
});

test("assessment summaries agree with the archived sample, generations and writing costs", () => {
  const folder = "docs/rsi/assessment-changes/";
  const guide = read("docs/rsi/README.md");
  const audit = read("scripts/rsi/evaluation/audit_assessment.py");
  const checksum = field => {
    const found = audit.match(new RegExp("^" + field + ' = "([a-f0-9]{64})"$', "m"));
    assert.ok(found, "The public reader needs the " + field + " digest");
    return found[1];
  };
  const verified = (file, digest) => {
    const raw = read(folder + file);
    assert.equal(createHash("sha256").update(raw).digest("hex"), digest, file);
    return JSON.parse(raw);
  };
  const stats = verified("statistics.lock", checksum("STATISTICS"));
  const result = verified("statistics.json", stats.files["statistics.json"]);
  const labels = verified("outcomes.lock", stats.outcomes);
  const { unique, groups, paths } = verified("usage.json", checksum("RESOURCES"));
  assert.equal(labels.changed + labels.stable, result.targets);
  assert.equal(result.months.reduce((a, b) => a + b, 0), result.targets);
  assert.equal(Object.values(groups).reduce((n, batch) => n + batch.n, 0), unique.n);
  assert.equal(groups.shared.n, result.blocks);
  assert.equal(unique.n, 15 * result.blocks);
  for (const path of Object.values(paths)) assert.equal(path.n, 5 * result.blocks);
  const scores = ["learning", "decisions", "procedure", "credit", "order"].map(name => {
    const { met, required, criteria } = result.families[name];
    assert.equal(Object.values(criteria).filter(Boolean).length, met);
    assert.equal(Object.keys(criteria).length, required);
    return met + "/" + required;
  });
  const summary = [result.targets, result.months.length, labels.changed, ...scores].join(" | ");
  assert.ok(guide.includes("| " + summary + " |"), "Check the assessment sample and criteria");
  const tokens = unique.tokens.total_tokens.total.toLocaleString("en-US");
  const counts = [unique.status.valid ?? 0, unique.n].join(" / ");
  assert.ok(guide.includes("| Assessments | " + counts + " | " + tokens + " |"));
  const findings = read(folder + "RESULTS.md");
  const curves = verified("trajectories.json", stats.files["trajectories.json"]);
  for (let g = 1; g <= 5; g++) {
    const row = curves["paired.G" + g];
    const values = ["C", "D", "A", "J", "E"].map(k => row.scores[k].toFixed(6));
    const expected = "| G" + g + " | " + values.join(" | ") + " |";
    assert.equal(findings.split("\n").filter(s => s === expected).length, 1, expected);
  }
  for (const [, file] of editions) {
    const items = read(file).split("\n").filter(row => row.includes("](" + folder + "RESULTS.md)"));
    assert.equal(items.length, 1);
    assert.ok(items[0].includes(result.targets.toString()), file + " needs the number of later papers");
  }
});

// Read nested route declarations without starting the app or its network clients.
function pageRoutes() {
  const src = ts.createSourceFile("App.tsx", read("frontend/src/App.tsx"), ts.ScriptTarget.Latest);
  const routes = [];
  function visit(node, prefix = "") {
    const tag = ts.isJsxElement(node) ? node.openingElement : node;
    if ((ts.isJsxOpeningElement(tag) || ts.isJsxSelfClosingElement(tag)) && tag.tagName.getText(src) === "Route") {
      const attr = key => tag.attributes.properties.find(p => p.name?.getText(src) === key)?.initializer;
      const path = attr("path")?.text;
      const target = attr("element")?.expression?.tagName?.getText(src);
      if (path) prefix += "/" + path;
      if (target && !prefix.includes("*") && !ts.isJsxElement(node)) routes.push([prefix || "/", target]);
      if (ts.isJsxElement(node)) node.children.forEach(child => visit(child, prefix));
      return;
    }
    ts.forEachChild(node, child => visit(child, prefix));
  }
  visit(src);
  return routes;
}

test("both README editions lead to the same localized pages, filters and resources", () => {
  const routes = pageRoutes();
  const home = file => read("frontend/src/pages/home/" + file + ".tsx");
  const sources = home("SourceDirectory");
  const targets = ["catalog", "supported-models", "databases", "literature"];
  assert.match(home("Coverage"), /id="catalog"/);
  assert.match(home("SupportedModels"), /id="supported-models"/);
  assert.match(sources, /data:\s*"databases"/);
  assert.match(sources, /literature:\s*"literature"/);
  const { models } = JSON.parse(read("frontend/src/lib/hostedCatalog.json"));
  const names = Object.values(models).flat().map(item => item.name.split(" · ")[0]);
  const pages = new Map([
    ["/", "HomePage"], ["/agent/chat", "ChatPage"], ["/databases", "DatabasePage"],
    ["/models", "ModelPlazaPage"], ["/models/profiles", "ProfileLibrary"],
    ["/models/training", "CustomModelTrainingPage"], ["/models/rsi", "RSIPlazaPage"],
  ]);
  const links = editions.map(([lang, file]) => {
    const found = new Set();
    const markdown = read(file);
    for (const mode of ["agent", "scientist", "researcher"]) {
      assert.ok(markdown.includes("](docs/manual/" + lang + "/" + mode + ".md)"), file + " needs " + mode);
    }
    marked.walkTokens(marked.lexer(markdown), token => {
      if (token.type !== "link" || !/^https?:\/\//.test(token.href)) return;
      const url = new URL(token.href);
      if (url.hostname !== "venusfactory.bio") return;
      assert.equal(url.origin, "https://venusfactory.bio");
      if (url.pathname.startsWith("/assets/")) {
        assert.ok(existsSync(new URL("frontend/public" + url.pathname, root)), url.href);
        found.add(url.pathname);
        return;
      }
      assert.equal(url.pathname.split("/")[1], lang, file + " links to " + url.href);
      const path = url.pathname.slice(lang.length + 1) || "/";
      const match = routes.find(([pattern, page]) => page === pages.get(path) && matchPath(pattern, path));
      assert.ok(match, file + " links to an unknown page " + path);
      if (url.hash) {
        assert.equal(match[1], "HomePage");
        assert.ok(targets.includes(url.hash.slice(1)), url.href);
      }
      if (url.searchParams.has("q")) {
        assert.equal(match[1], "ModelPlazaPage");
        assert.ok(names.includes(url.searchParams.get("q")), "Example missing from catalog " + url.href);
      }
      found.add(path + url.search + url.hash);
    });
    const filters = ["model", "tool", "inference"].map(kind => "/models?source=platform&kind=" + kind);
    for (const page of [...pages.keys(), "/agent/chat?mode=agent", ...filters, ...targets.map(id => "/#" + id)]) {
      assert.ok(found.has(page), file + " is missing " + page);
    }
    return found;
  });
  assert.deepEqual(links[0], links[1]);
});

test("the forecast adjustment tables match the released per-generation data", () => {
  const folder = "docs/rsi/assessment-changes/corrections/";
  const rows = read(folder + "README.md").split("\n");
  const manifest = JSON.parse(read(folder + "sources.json"));
  const csv = name => {
    const content = read(folder + name);
    assert.equal(createHash("sha256").update(content).digest("hex"), manifest.outputs[name]);
    const [header, ...body] = content.trimEnd().split("\n");
    const fields = header.split(",");
    assert.equal(body.length, manifest.counts[name]);
    return body.map(line => {
      const values = line.split(",");
      assert.equal(values.length, fields.length);
      return Object.fromEntries(fields.map((key, i) => [key, values[i]]));
    });
  };
  const table = (name, numbers) => {
    const entry = "| " + [name, ...numbers].join(" | ") + " |";
    assert.equal(rows.filter(line => line === entry).length, 1, "Check " + entry);
  };
  const levels = csv("levels.csv");
  const changes = csv("differences.csv");
  const intervals = csv("uncertainty.csv");
  const displayed = ["shared.G1", "paired.G2", "paired.G3", "paired.G4", "paired.G5"];
  const value = number => {
    assert.ok(number !== "" && Number.isFinite(Number(number)));
    return Number(number).toFixed(6);
  };
  for (const group of displayed) {
    const item = levels.find(r => r.group === group && r.reference === "C" && r.alternative === "D");
    const keys = ["before", "move_rms", "alignment", "gain", "midpoint_gain"];
    table(group.split(".")[1], keys.map(key => value(item[key])));
  }
  const label = group => group === "swapped.G5" ? "exchanged" :
    displayed.includes(group) ? group.split(".")[1] : group.split(".")[0];
  for (const item of changes.filter(row => row.reference === "C")) {
    const keys = ["gain_change", "start_term", "size_term", "alignment_term"];
    table(label(item.to_group) + " − " + label(item.from_group), keys.map(key => value(item[key])));
  }
  for (const row of levels.filter(r => r.group === "paired.G5" && r.alternative !== "D")) {
    const limits = intervals.find(r => r.sampling === "months" && r.quantity === "gain"
      && r.to_group === row.group && r.reference === row.reference && r.alternative === row.alternative);
    const cutoff = Number(row.move_rms) / (2 * Number(row.start_rmse));
    table(row.reference + " → " + row.alternative, [
      value(row.move_rms), value(row.alignment), value(cutoff), value(row.gain),
      "[" + value(limits.lower95) + ", " + value(limits.upper95) + "]",
    ]);
  }
  for (const [, name] of editions) assert.ok(read(name).includes("](" + folder + "README.md)"));
  assert.ok(read("docs/rsi/README.md").includes("](assessment-changes/corrections/README.md)"));
  assert.ok(read("docs/rsi/assessment-changes/README.md").includes("](corrections/README.md)"));
});

test("revision alert summaries distinguish a stopped study from a model evaluation", () => {
  const folder = "docs/rsi/revision-alerts/";
  const stopText = read(folder + "stop.json");
  const stop = JSON.parse(stopText);
  const digest = text => createHash("sha256").update(text).digest("hex");
  assert.ok(read("scripts/rsi/evaluation/audit_alerts.py").includes(digest(stopText)));
  const evidence = name => {
    const text = read(folder + name);
    assert.equal(digest(text), stop.records[name]);
    return JSON.parse(text);
  };
  const trace = evidence("development_trace.json");
  const gate = evidence("admission.json");
  const allocation = evidence("eligibility.json").allocation;
  assert.equal(gate.admitted, false);
  assert.deepEqual(gate.events, trace.allocated);
  assert.equal(trace.total.events, trace.primary.by_membership[1][1]);
  assert.equal(trace.total.events_without_contact, 0);
  assert.deepEqual([stop.requests, stop.scored, stop.model_tokens], [0, 0, 0]);
  for (const [key, row] of Object.entries(allocation.evaluation)) {
    assert.equal(stop.reserved[key], row.targets);
  }
  const assigned = gate.events.reduce((n, [events, rest]) => n + events + rest, 0);
  const guide = read("docs/rsi/README.md");
  assert.ok(guide.includes(String(assigned) + " papers assigned to development"));
  for (const [, name] of editions) {
    const row = read(name).split("\n").find(line => line.includes("](" + folder + "RESULTS.md)"));
    assert.ok(row, name);
    for (const n of [trace.total.papers, trace.total.events]) {
      assert.ok(row.includes(n.toLocaleString("en-US")), name);
    }
  }
  const tables = marked.lexer(read(folder + "RESULTS.md")).filter(item => item.type === "table");
  const numbers = table => table.rows.map(row => row.slice(1).map(cell => Number(cell.text.replace(/[*,]/g, ""))));
  assert.deepEqual(numbers(tables[0]), [...Object.values(trace.periods), trace.total].map(item =>
    [item.papers, item.events, item.no_direct_contact, item.events_without_contact]));
  assert.deepEqual(numbers(tables[1]).map(row => row.slice(0, 2)), gate.events.map(([yes, no]) => [yes + no, yes]));
});

test("both guides distinguish a failed reservation from zero token usage", () => {
  const folder = "docs/rsi/revision-transfer/";
  const sha = raw => createHash("sha256").update(raw).digest("hex");
  const raw = read(folder + "interruption.json");
  const stop = JSON.parse(raw);
  const gate = JSON.parse(read(folder + "admission.json"));
  const allocation = JSON.parse(read(folder + "eligibility.json")).allocation;
  const targets = Object.values(allocation.evaluation).reduce((n, row) => n + row.targets, 0);
  assert.ok(read("scripts/rsi/evaluation/audit_transfer.py").includes(sha(raw)));
  assert.equal(sha(read(folder + "design.lock")), stop.design);
  assert.equal(sha(read(folder + "packet_g1.lock")), stop.packet);
  assert.equal(gate.admitted, true);
  assert.equal(stop.reserved + stop.unreserved, stop.scheduled);
  assert.equal(stop.rows.length, stop.reserved);
  assert.equal(stop.rows.length, stop.charges.missing.total_tokens);
  assert.equal(stop.charges.totals.total_tokens, null);
  assert.deepEqual([stop.launched, stop.scored], [0, 0]);
  assert.deepEqual(stop.events[1].started, []);
  for (const [, name] of editions) {
    const line = read(name).split("\n").find(x => x.includes("](" + folder + "RESULTS.md)"));
    assert.ok(line?.includes(String(targets)), name);
  }
  const tables = marked.lexer(read(folder + "RESULTS.md")).filter(t => t.type === "table");
  const values = table => table.rows.map(r => r.slice(1).map(cell => Number(cell.text.replaceAll(",", ""))));
  assert.deepEqual(values(tables[1]), gate.events.map(([yes, no]) => [yes + no, yes]));
  const waves = gate.counts.map(r => [r.install_mistake, r.return_mistake, r.keep_mistake]);
  const sum = waves.reduce((a, v) => a.map((x, i) => x + v[i]), [0, 0, 0]);
  assert.deepEqual(values(tables[2]), [...waves, sum]);
});
