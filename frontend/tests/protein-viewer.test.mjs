import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { inflateSync } from "node:zlib";
import drawings from "../src/pages/home/illustrations.json" with { type: "json" };
import { render } from "../scripts/render-protein-posters.mjs";
import { illustrations, step, wrap, drag } from "../src/pages/home/proteinViews.ts";
import { makeRenderer } from "../src/pages/home/ribbonRenderer.ts";
import { buildRibbon } from "../src/pages/home/ribbonMesh.ts";

test("the visible records match the stored chain labels and deposited resolutions", () => {
  assert.equal(drawings.length, 5);
  assert.deepEqual(drawings.map(d => d.id), illustrations.map(d => d.id));
  for (const record of drawings) {
    assert.match(record.sourceSha256, /^[a-f0-9]{64}$/);
    const label = illustrations.find(view => view.id === record.id);
    assert.equal(record.chains.length, record.points.length);
    assert.equal(label.chains, record.chains);
    assert.equal(label.resolution, record.resolution);
    assert.ok(record.points.every(chain => chain.length > 1 && chain.every(row =>
      row.length === 4 && row.every(Number.isInteger) && [0, 1, 2].includes(row[3]))));
  }
});

test("manual rotation respects the initial pose and the viewer wraps in both directions", () => {
  const pose = Object.freeze([1, 0, -1]);
  assert.deepEqual(step(step(pose, "ArrowRight"), "ArrowLeft"), pose);
  assert.ok(Math.abs(step(step(pose, "ArrowDown"), "ArrowUp")[0] - pose[0]) < 1e-10);
  assert.equal(step(pose, "Escape"), undefined);
  assert.deepEqual(drag(pose, 100, 0), [1, 1.3, -1]);
  assert.equal(wrap(-1), illustrations.length - 1);
  assert.equal(wrap(illustrations.length), 0);
  assert.equal(wrap(-illustrations.length - 2), illustrations.length - 2);
  assert.ok(!makeRenderer({ width: 158, height: 154, getContext: () => null }));
});

// The poster encoder writes a single IDAT chunk with unfiltered RGBA rows.
// Compare the decoded pixels, independent of zlib's compression level.
for (const { id, pose, palette } of illustrations) {
  test(id + " has a valid surface, a matching fallback image and a distinct rotated view", () => {
    const mesh = buildRibbon(id);
    assert.ok(mesh.vertices.length > 0 && mesh.vertices.length % 3 === 0);
    assert.ok(mesh.vertices.every(Number.isFinite));
    assert.ok(mesh.triangles.length > 0 && mesh.triangles.length % 3 === 0);
    assert.ok(mesh.triangles.every(v => v < mesh.vertices.length / 3));
    const png = readFileSync(new URL("../src/assets/poster-" + id + ".png", import.meta.url));
    assert.equal(png.toString("hex", 0, 8), "89504e470d0a1a0a");
    const width = png.readUInt32BE(16), height = png.readUInt32BE(20);
    assert.deepEqual([width, height], [158, 154]);
    assert.equal(png.toString("ascii", 37, 41), "IDAT");
    const image = inflateSync(png.subarray(41, 41 + png.readUInt32BE(33)));
    const bytes = width * 4;
    const rgba = render(id, pose, palette);
    for (let row = 0; row < height; row++) {
      const start = (bytes + 1) * row;
      assert.equal(image[start], 0);
      assert.ok(rgba.subarray(row * bytes, (row + 1) * bytes).equals(image.subarray(start + 1, start + 1 + bytes)));
    }
    const opaque = rgba.filter((value, index) => index % 4 === 3 && value === 255).length;
    assert.ok(opaque > width * height * 0.06 && opaque < width * height * 0.9);
    assert.ok(!rgba.equals(render(id, step(pose, "ArrowRight"), palette)));
  });
}
