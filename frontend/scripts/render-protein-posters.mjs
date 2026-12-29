// Render the same initial pose for loading, reduced motion and non-canvas browsers.
// Run with Node 24 from frontend, using the existing TypeScript test resolver.
import { crc32, deflateSync } from "node:zlib";
import { writeFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { buildRibbon } from "../src/pages/home/ribbonMesh.ts";
import { makeRenderer } from "../src/pages/home/ribbonRenderer.ts";
import { illustrations } from "../src/pages/home/proteinViews.ts";

export function render(id, pose, palette, width = 158, height = 154) {
  const pixels = Buffer.alloc(4 * width * height);
  const ctx = {
    createImageData(w, h) { return { data: new Uint8ClampedArray(w * h * 4) }; },
    putImageData({ data }) { pixels.set(data); },
  };
  const paint = makeRenderer({ width, height, getContext: () => ctx });
  paint(buildRibbon(id), pose, palette);
  return pixels;
}

function number(n) {
  const bytes = Buffer.alloc(4);
  bytes.writeUInt32BE(n);
  return bytes;
}

function chunk(tag, data) {
  const content = Buffer.concat([Buffer.from(tag), data]);
  return Buffer.concat([number(data.length), content, number(crc32(content))]);
}

function encode(pixels, w, h) {
  const bytes = w * 4;
  const rows = Buffer.alloc((bytes + 1) * h);
  for (let y = 0; y < h; y++) {
    pixels.copy(rows, (bytes + 1) * y + 1, bytes * y, bytes * (y + 1));
  }
  return Buffer.concat([
    Buffer.from("89504e470d0a1a0a", "hex"),
    chunk("IHDR", Buffer.concat([number(w), number(h), Buffer.from([8, 6, 0, 0, 0])])),
    chunk("IDAT", deflateSync(rows)),
    chunk("IEND", Buffer.alloc(0)),
  ]);
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  for (const { id, pose, palette } of illustrations) {
    const png = encode(render(id, pose, palette), 158, 154);
    writeFileSync(new URL(`../src/assets/poster-${id}.png`, import.meta.url), png, { flag: "wx" });
    console.log(id, png.length);
  }
}
