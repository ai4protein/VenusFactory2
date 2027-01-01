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
  const indexed = new Set();
  for (const name of ["README.md", "STUDIES.md"]) {
    const text = read("docs/rsi/" + name);
    for (const [, path] of text.matchAll(/\]\(([^\s)]+)\)/g)) {
      if (/^(?:https?:|mailto:|#)/.test(path)) continue;
      const target = new URL(path, home);
      assert.ok(existsSync(target), name + " has a broken link to " + path);
      if (name === "STUDIES.md" && path.includes("/")) indexed.add(path.split("/")[0]);
    }
  }
  assert.deepEqual([...indexed].sort(), documented);
  for (const [, name] of editions) {
    assert.ok(read(name).includes("](docs/rsi/README.md)"), name + " needs the study guide");
  }
});

test("English and Chinese README editions point to the same Scientist evidence", () => {
  const links = editions.map(([, name]) =>
    [...read(name).matchAll(/\]\((docs\/rsi\/[^)#]+\.md)\)/g)].map(match => match[1]).sort(),
  );
  assert.deepEqual(links[0], links[1]);
  const studies = read("docs/rsi/STUDIES.md");
  for (const path of links[0]) {
    if (path === "docs/rsi/README.md") continue;
    assert.ok(studies.includes("](" + path.slice("docs/rsi/".length) + ")"), "Study index is missing " + path);
  }
});
