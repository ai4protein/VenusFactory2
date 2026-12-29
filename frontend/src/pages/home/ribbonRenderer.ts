import type { Surface, Vector, View } from "./ribbonMesh";
export { buildRibbon } from "./ribbonMesh";

// A small orthographic rasterizer avoids a WebGL context on the landing page.
// All surfaces rotate in three dimensions before visibility and shading are computed.
const blue = [
  "101c49", "18295d", "253e83", "2d52a3", "386bba", "4b86cf",
  "5c9ddd", "78bce8", "98d7ee", "b5e8f6", "d1f4fb", "eafaff",
].map(hex => [0, 2, 4].map(k => parseInt(hex.slice(k, k + 2), 16)));
export const palettes = {
  blue,
  green: blue.map(([r, g, b]) => [r, Math.round(b * 0.81), Math.min(255, Math.round(g * 1.04))]),
  violet: blue.map(([r, g, b]) => [g, r, b]),
};

function rotate(x: number, y: number, z: number, [a, b, c]: View): Vector {
  [y, z] = [y * Math.cos(a) - z * Math.sin(a), y * Math.sin(a) + z * Math.cos(a)];
  [x, z] = [x * Math.cos(b) + z * Math.sin(b), -x * Math.sin(b) + z * Math.cos(b)];
  return [x * Math.cos(c) - y * Math.sin(c), x * Math.sin(c) + y * Math.cos(c), z];
}

function project(source: Float32Array, v: Float32Array, pose: View, w: number, h: number) {
  const a = rotate(1, 0, 0, pose);
  const b = rotate(0, 1, 0, pose);
  const c = rotate(0, 0, 1, pose);
  let x0 = Infinity, y0 = Infinity, z0 = Infinity;
  let x1 = -Infinity, y1 = -Infinity, z1 = -Infinity;
  for (let i = 0; i < source.length; i += 3) {
    const x = source[i], y = source[i + 1], z = source[i + 2];
    v[i] = x * a[0] + y * b[0] + z * c[0];
    v[i + 1] = x * a[1] + y * b[1] + z * c[1];
    v[i + 2] = x * a[2] + y * b[2] + z * c[2];
    x0 = Math.min(x0, v[i]); x1 = Math.max(x1, v[i]);
    y0 = Math.min(y0, v[i + 1]); y1 = Math.max(y1, v[i + 1]);
    z0 = Math.min(z0, v[i + 2]); z1 = Math.max(z1, v[i + 2]);
  }
  const zoom = 0.966 * Math.min(w / (x1 - x0), h / (y1 - y0));
  for (let i = 0; i < source.length; i += 3) {
    v[i] = w / 2 + (v[i] - (x0 + x1) / 2) * zoom;
    v[i + 1] = h / 2 - (v[i + 1] - (y0 + y1) / 2) * zoom;
    v[i + 2] = (v[i + 2] - z0) * zoom;
  }
  return { zoom, depth: zoom * (z1 - z0) };
}

function rasterize(surface: Surface, v: Float32Array, w: number, h: number, z: Float32Array,
    light: Float32Array, depth: number) {
  const { triangles, loops } = surface;
  z.fill(-1);
  for (let i = 0; i < triangles.length; i += 3) {
    const a = 3 * triangles[i], b = 3 * triangles[i + 1], c = 3 * triangles[i + 2];
    const x0 = v[a], y0 = v[a + 1];
    const left = Math.max(0, Math.ceil(Math.min(x0, v[b], v[c])));
    const right = Math.min(w - 1, Math.floor(Math.max(x0, v[b], v[c])));
    if (left > right) continue;
    const top = Math.max(0, Math.ceil(Math.min(y0, v[b + 1], v[c + 1])));
    const bottom = Math.min(h - 1, Math.floor(Math.max(y0, v[b + 1], v[c + 1])));
    if (top > bottom) continue;
    const dx = v[b] - x0, dy = v[b + 1] - y0, dz = v[b + 2] - v[a + 2];
    const ex = v[c] - x0, ey = v[c + 1] - y0, ez = v[c + 2] - v[a + 2];
    const det = dx * ey - dy * ex;
    if (Math.abs(det) < 1e-6) continue;
    const nx = dy * ez - dz * ey, ny = dz * ex - dx * ez;
    const norm = Math.sign(det) / Math.sqrt(nx * nx + ny * ny + det * det);
    const diffuse = (-0.42 * nx - 0.66 * ny + 0.615 * det) * norm;
    const base = 1.4 + 5.9 * Math.max(-0.13, diffuse) + 0.8 * norm * det - 0.5 * loops[triangles[i]];
    for (let y = top; y <= bottom; y++) {
      for (let x = left; x <= right; x++) {
        const u = ((x - x0) * ey - (y - y0) * ex) / det;
        const t = ((y - y0) * dx - (x - x0) * dy) / det;
        if (u < -0.0001 || t < -0.0001 || u + t > 1.0001) continue;
        const k = y * w + x;
        const d = v[a + 2] + dz * u + ez * t;
        if (d <= z[k]) continue;
        z[k] = d;
        light[k] = base + 3.3 * d / depth;
      }
    }
  }
}

// Reuse the frame buffers. Only switching to a larger molecule needs extra space.
export function makeRenderer(canvas: HTMLCanvasElement) {
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  const w = canvas.width, h = canvas.height;
  const pixels = ctx.createImageData(w, h);
  const z = new Float32Array(w * h), light = new Float32Array(w * h);
  const neighbours = [-1, 1, -w, w];
  let v = new Float32Array();
  return (mesh: Surface, pose: View, palette: keyof typeof palettes) => {
    if (v.length < mesh.vertices.length) v = new Float32Array(mesh.vertices.length);
    const { zoom, depth } = project(mesh.vertices, v, pose, w, h);
    rasterize(mesh, v, w, h, z, light, depth);
    const rgb = pixels.data;
    const colors = palettes[palette];
    rgb.fill(0);
    for (let y = 1; y < h - 1; y++) {
      for (let x = 1; x < w - 1; x++) {
        const k = y * w + x;
        if (z[k] < 0) continue;
        let shade = light[k], edge = false;
        for (const step of neighbours) {
          const gap = z[k] - z[k + step];
          if (z[k + step] < 0 || gap > zoom * 3.7) edge = true;
          if (gap < -zoom * 1.4) shade -= 1.25;
        }
        const level = Math.round(shade - (edge ? 1.9 : 0) + ((x + y) % 2 ? 0.22 : -0.22));
        const color = colors[Math.max(0, Math.min(colors.length - 1, level))];
        rgb[4 * k] = color[0]; rgb[4 * k + 1] = color[1];
        rgb[4 * k + 2] = color[2]; rgb[4 * k + 3] = 255;
      }
    }
    ctx.putImageData(pixels, 0, 0);
  };
}
