import type { View } from "./ribbonMesh";
import type { palettes } from "./ribbonRenderer";

type Illustration = {
  id: string;
  chains: string;
  resolution: string;
  en: string;
  zh: string;
  pose: View;
  palette: keyof typeof palettes;
};

export const illustrations = [
  { id: "1GFL", chains: "A", resolution: "1.90", en: "Green fluorescent protein", zh: "绿色荧光蛋白",
    pose: [0, 0, -0.1], palette: "blue" },
  { id: "1MBN", chains: "A", resolution: "2.00", en: "Myoglobin", zh: "肌红蛋白",
    pose: [0.17, 1.43, 0.48], palette: "green" },
  { id: "1UBQ", chains: "A", resolution: "1.80", en: "Ubiquitin", zh: "泛素",
    pose: [0.7, 0.49, 0.42], palette: "violet" },
  { id: "4HHB", chains: "ABCD", resolution: "1.74", en: "Human deoxyhemoglobin", zh: "人脱氧血红蛋白",
    pose: [0.7, 0.49, 0.42], palette: "blue" },
  { id: "1CRN", chains: "A", resolution: "1.50", en: "Crambin", zh: "Crambin",
    pose: [0, 0, -0.05], palette: "green" },
] as const satisfies readonly Illustration[];

export const rotationInterval = 9600;
export const frameInterval = 55;

export function wrap(index: number) {
  return (index % illustrations.length + illustrations.length) % illustrations.length;
}

export function drag(start: View, x: number, y: number): View {
  return [start[0] + y * 0.013, start[1] + x * 0.013, start[2]];
}

export function step(start: View, key: string): View | undefined {
  switch (key) {
    case "ArrowUp": return [start[0] + 0.17, start[1], start[2]];
    case "ArrowDown": return [start[0] - 0.17, start[1], start[2]];
    case "ArrowLeft": return [start[0], start[1] - 0.17, start[2]];
    case "ArrowRight": return [start[0], start[1] + 0.17, start[2]];
  }
}
