// Display-only ribbons for the five curated illustrations. Input rows are
// C-alpha positions in hundredths of an angstrom, followed by a shape code.
import traces from "./illustrations.json" with { type: "json" };

export type Vector = [number, number, number];
export type View = readonly [number, number, number];
export type Surface = {
  vertices: Float32Array;
  triangles: Uint32Array;
  loops: Uint8Array;
};
const LOOP = 0;
const HELIX = 1;
const STRAND = 2;
const SEGMENTS = 6;
const SIDES = 8;

const add = (a: View, b: View): Vector => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
const sub = (a: View, b: View): Vector => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
const scale = (v: View, t: number): Vector => [v[0] * t, v[1] * t, v[2] * t];
const dot = (a: View, b: View) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
const length = (v: View) => Math.sqrt(dot(v, v));
const normalize = (v: View) => scale(v, 1 / (length(v) || 1));
const mix = (v: View, w: View, t: number) => add(scale(v, 1 - t), scale(w, t));
const project = (v: View, tangent: View) => sub(v, scale(tangent, dot(v, tangent)));
const cross = (a: View, b: View): Vector => [
  a[1] * b[2] - a[2] * b[1],
  a[2] * b[0] - a[0] * b[2],
  a[0] * b[1] - a[1] * b[0],
];

function spline(a: Vector, b: Vector, c: Vector, d: Vector, t: number): Vector {
  // Uniform Catmull-Rom interpolation along a contiguous trace.
  const curve = (k: number) => b[k] + 0.5 * t * (
    c[k] - a[k] + t * (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k] +
      t * (3 * (b[k] - c[k]) + d[k] - a[k]))
  );
  return [curve(0), curve(1), curve(2)];
}

function ribbon(rows: number[][], points: Vector[], faces: number[], loops: number[]) {
  const n = rows.length;
  if (n < 2) return;
  const index = (i: number) => Math.min(n - 1, Math.max(i, 0));
  const shape = (i: number) => rows[i]?.[3] ?? LOOP;
  const raw = rows.map(([x, y, z]): Vector => [x / 100, y / 100, z / 100]);
  const ca = (i: number) => raw[index(i)];
  const centers = raw.map((v, i) => mix(v, mix(ca(i - 1), ca(i + 1), 0.5), 0.5));
  const path = raw.map((v, i) => mix(v, centers[i], [0.34, 0.095, 1][shape(i)]));
  const point = (i: number) => path[index(i)];
  const sample = (t: number) => {
    const i = Math.floor(t);
    return spline(point(i - 1), point(i), point(i + 1), point(i + 2), t - i);
  };

  // Maintain a consistent frame along the curve. Use a local helical axis
  // and the transverse direction of a neighbouring strand when available.
  function reference(i: number, direction: Vector, previous: Vector): Vector {
    if (shape(i) === HELIX) {
      const left = add(ca(i - 3), add(ca(i - 2), ca(i - 1)));
      const right = add(ca(i + 3), add(ca(i + 2), ca(i + 1)));
      return normalize(sub(right, left));
    }
    if (shape(i) !== STRAND) return previous;
    let best = 8.7;
    let axis = sub(raw[i], centers[i]);
    for (let j = 0; j < n; j++) {
      if (Math.abs(i - j) < 4 || shape(j) !== STRAND) continue;
      const delta = sub(point(j), point(i));
      const distance = length(delta) + Math.abs(dot(direction, delta)) * 0.75;
      if (distance < best && Math.abs(dot(normalize(delta), direction)) < 0.67) {
        axis = delta;
        best = distance;
      }
    }
    return normalize(axis);
  }

  let previous: Vector = [0, 1, 0];
  const frames = path.map((_, i) => {
    const d = normalize(sub(point(i + 1), point(i - 1)));
    let across = project(reference(i, d, previous), d);
    if (length(across) < 0.04) {
      across = cross(d, Math.abs(d[0]) < 0.8 ? [1, 0, 0] : [0, 1, 0]);
    }
    previous = normalize(dot(across, previous) < 0 ? scale(across, -1) : across);
    return previous;
  });
  const axes = frames.map((v, i) =>
    normalize(add(scale(v, 2), add(frames[index(i - 1)], frames[index(i + 1)]))));
  const ends = path.map((_, i) => {
    let end = i;
    while (shape(end) === STRAND) end++;
    return end - 0.35;
  });

  let before: Vector | undefined;
  for (let step = 0; step <= (n - 1) * SEGMENTS; step++) {
    const f = step / SEGMENTS;
    const i = Math.floor(f);
    const j = Math.round(f);
    const kind = shape(j);
    const center = sample(f);
    const tangent = normalize(sub(sample(Math.min(f + 0.015, n - 1)), sample(Math.max(0, f - 0.015))));
    let wide = normalize(project(mix(axes[i], axes[index(i + 1)], f - i), tangent));
    if (before && dot(wide, before) < 0) wide = scale(wide, -1);
    before = wide;
    const thin = normalize(cross(tangent, wide));
    let width = [0.4, 1.31, 1.22][kind];
    const thickness = [0.4, 0.255, 0.23][kind];
    if (kind === STRAND && ends[j] - f < 1.22) {
      width = Math.max(0.11, (ends[j] - f + 0.17) * 1.59);
    }
    if (kind !== LOOP && shape(i) !== shape(i + 1) && shape(i) !== STRAND) {
      width *= 0.45 + 0.55 * Math.min(1, Math.abs(0.5 - (f - i)) * 4);
    }
    const offset = points.length;
    const corner = (t: number) => kind === LOOP ? t : Math.sign(t) * Math.abs(t) ** 0.48;
    for (let k = 0; k < SIDES; k++) {
      const angle = 2 * Math.PI * k / SIDES;
      const u = scale(wide, width * corner(Math.cos(angle)));
      const v = scale(thin, thickness * corner(Math.sin(angle)));
      points.push(add(center, add(u, v)));
      loops.push(Number(kind === LOOP));
      if (step === 0) continue;
      const a = offset + k;
      const b = offset + (k + 1) % SIDES;
      faces.push(a - SIDES, b - SIDES, a, a, b - SIDES, b);
    }
  }
}

export function buildRibbon(id: string): Surface {
  const entry = traces.find(t => t.id === id);
  if (!entry) throw new Error("Unknown illustration");
  const points: Vector[] = [];
  const faces: number[] = [];
  const loops: number[] = [];
  for (const chain of entry.points) {
    // Do not bridge missing segments or the boundaries between chains.
    let start = 0;
    for (let i = 1; i < chain.length; i++) {
      const [x, y, z] = chain[i];
      const [a, b, c] = chain[i - 1];
      if (Math.hypot(x - a, y - b, z - c) > 520) {
        ribbon(chain.slice(start, i), points, faces, loops);
        start = i;
      }
    }
    ribbon(chain.slice(start), points, faces, loops);
  }
  const vertices = new Float32Array(points.length * 3);
  points.forEach((point, i) => vertices.set(point, i * 3));
  return { vertices, triangles: Uint32Array.from(faces), loops: Uint8Array.from(loops) };
}
