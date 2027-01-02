/** Keep the two public catalog tables in step with the homepage. Requires Node 24. */
import { readFileSync, writeFileSync } from "node:fs";
import { isDeepStrictEqual } from "node:util";
import { fetchSnapshot } from "./catalogue-snapshot.mjs";
import { variantCount } from "../src/lib/platformCoverage.ts";
import { inGroup } from "../src/lib/sourceDirectory.ts";
import hosted from "../src/lib/hostedCatalog.json" with { type: "json" };
import profiles from "../src/profiles/stats.json" with { type: "json" };

const start = "<!-- catalog:start -->";
const end = "<!-- catalog:end -->";

export function catalogTable(lang) {
  const zh = lang === "zh";
  const site = "https://venusfactory.bio/" + lang;
  const { counts, date } = hosted;
  const kinds = [
    [counts.finetuned, zh ? "微调模型" : "fine-tuned"],
    [counts.pretrained, zh ? "预训练模型" : "pretrained"],
    [counts.foundation, zh ? "基础模型" : "backbones"],
    [counts.trained, zh ? "独立训练模型" : "independently trained"],
  ].filter(([n]) => n > 0).map(([n, label]) => n + (zh ? " 个" : " ") + label);
  const row = (href, title, value, detail) => `| [${title}](${site}${href}) | **${value}** | ${detail} |`;
  const filter = "/models?source=platform&kind=";
  return [
    zh ? "| 资源 | 数量 | 范围 |" : "| Resource | Count | Coverage |",
    "| --- | ---: | --- |",
    row(filter + "model", zh ? "服务端模型版本" : "Server model variants",
      variantCount(counts), kinds.join(zh ? "、" : ", ")),
    row(filter + "inference", zh ? "已启用推理" : "Inference enabled", counts.enabled,
      zh ? `已计入服务端模型总数（官网快照 ${date}）` : `Subset of the variants above marked ready for inference on ${date}`),
    row(filter + "tool", zh ? "分析与检索工具" : "Analysis and search tools", counts.tools,
      zh ? "工具单独计数，含仅限本地的 [VenusMine](docs/manual/zh/settings.md)" : "Counted separately. [VenusMine](docs/manual/en/settings.md) requires a local installation."),
    row("/models/profiles", zh ? "Pfam 家族模型" : "Pfam profiles", profiles.count,
      zh ? `${profiles.panels} 组固定参考集，共 ${profiles.references.toLocaleString("en-US")} 条人类 UniProt 记录`
        : `${profiles.panels} fixed panels covering ${profiles.references.toLocaleString("en-US")} human UniProt records`),
    row("#databases", zh ? "数据库与数据服务" : "Data resources", inGroup("data").length,
      zh ? "包括 UniProt、PDB、InterPro 和 Open Targets" : "Includes UniProt, PDB, InterPro and Open Targets"),
    row("#literature", zh ? "文献来源" : "Literature sources", inGroup("literature").length,
      inGroup("literature").map(item => item.name).join(zh ? "、" : ", ")),
  ].join("\n");
}

export function updatedReadme(source, lang) {
  const parts = source.split(start);
  const tail = parts[1]?.split(end);
  if (parts.length !== 2 || tail?.length !== 2 || parts[0].includes(end)) {
    throw new Error("Expected exactly one catalog:start / catalog:end pair");
  }
  const newline = source.includes("\r\n") ? "\r\n" : "\n";
  const table = catalogTable(lang).replaceAll("\n", newline);
  return parts[0] + start + newline + newline + table + newline + newline + end + tail[1];
}

// The snapshot records no model IDs. Compare the public fields as multisets,
// retaining duplicate display names and ignoring pagination order and date.
export function catalogDifferences(snapshot, live) {
  const differences = [];
  for (const [key, count] of Object.entries(live.counts)) {
    if (snapshot.counts[key] !== count) {
      differences.push(`${key} count ${snapshot.counts[key]} → ${count}`);
    }
  }
  const rows = entries => entries.map(({ name, category, enabled }) =>
    JSON.stringify([name, category, enabled])).sort();
  for (const [key, entries] of Object.entries(live.models)) {
    if (!isDeepStrictEqual(rows(snapshot.models[key]), rows(entries))) {
      differences.push(key + " model names, categories or inference flags changed");
    }
  }
  return differences;
}

if (import.meta.main) {
  const flag = process.argv[2];
  if (process.argv.length !== 3 || !["--check", "--check-live", "--write"].includes(flag)) {
    throw new Error("Use node frontend/scripts/sync-readme.mjs --check, --check-live or --write");
  }
  // Validate both sets of markers before touching either file.
  const changes = ["en", "zh"].map(lang => {
    const name = lang === "en" ? "README.md" : "README_CN.md";
    const file = new URL("../../" + name, import.meta.url);
    const source = readFileSync(file, "utf8");
    return { name, file, source, result: updatedReadme(source, lang) };
  });
  for (const { name, file, source, result } of changes) {
    if (source === result) continue;
    if (flag !== "--write") {
      console.error(name + " is stale. Run node frontend/scripts/sync-readme.mjs --write");
      process.exitCode = 1;
    } else {
      writeFileSync(file, result);
      console.log("Updated " + name);
    }
  }
  if (flag === "--check-live") {
    const live = await fetchSnapshot();
    const differences = catalogDifferences(hosted, live);
    if (differences.length) {
      console.error("Check frontend/src/lib/hostedCatalog.json for changes in " + differences.join(", "));
      process.exitCode = 1;
    } else if (!process.exitCode) {
      console.log(`Both README tables are current. The ${hosted.date} snapshot matches the public catalog on ${live.date}.`);
    }
  }
}
