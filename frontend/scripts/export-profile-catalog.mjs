/** Emit the full directory, including paper attribution and browser links. */
import assert from "node:assert/strict";
import { writeFileSync } from "node:fs";
import { releases } from "../src/profiles/releases.ts";
import names from "../src/profiles/names.zh.json" with { type: "json" };
import papers from "../src/profiles/papers.json" with { type: "json" };
import { profileCsv } from "./profile-csv.mjs";

const csv = profileCsv(releases, names, papers).replaceAll("\n", "\r\n");
if (process.argv.length === 2) process.stdout.write(csv);
else {
  assert(process.argv.length === 3 && process.argv[2].endsWith(".csv"));
  writeFileSync(process.argv[2], csv, { flag: "wx" });
}
