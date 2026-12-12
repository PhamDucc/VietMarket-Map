import type { AreaFC, AreaProps, IndicatorDef } from "./types";

export const RAMP = ["#F3E9DC", "#E2C9A6", "#C79A6A", "#9C6639", "#5E3416"];
export const NO_DATA = "#E3E7E8";

const nf0 = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 });
const nf1 = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 1 });
export const fmt = (v: number | null | undefined, digits = 0) =>
  v === null || v === undefined || Number.isNaN(v) ? "chưa có" : (digits ? nf1 : nf0).format(v);

export function valueOf(p: AreaProps, ind: IndicatorDef["id"]): number | null {
  const v = p[ind as keyof AreaProps] as number | null | undefined;
  return v === undefined ? null : v;
}

/** Ngưỡng chia lớp theo phân vị; đã loại trùng, tăng dần. */
export function quantileBreaks(values: number[], classes = 5): number[] {
  const v = values.filter((x) => Number.isFinite(x)).sort((a, b) => a - b);
  if (v.length < 2) return [];
  const out: number[] = [];
  for (let i = 1; i < classes; i++) {
    const q = v[Math.min(v.length - 1, Math.floor((i * v.length) / classes))];
    if (out.length === 0 || q > out[out.length - 1]) out.push(q);
  }
  return out.filter((t) => t > v[0]);
}

export function classColors(nBreaks: number): string[] {
  const n = nBreaks + 1;
  if (n === 1) return [RAMP[2]];
  return Array.from({ length: n }, (_, i) => RAMP[Math.round((i * (RAMP.length - 1)) / (n - 1))]);
}

export function fillExpression(breaks: number[]): unknown[] {
  const colors = classColors(breaks.length);
  const step: unknown[] = ["step", ["get", "v"], colors[0]];
  breaks.forEach((b, i) => step.push(b, colors[i + 1]));
  const input = breaks.length ? step : colors[0];
  return ["case", ["==", ["typeof", ["get", "v"]], "number"], input, NO_DATA];
}

export function bboxOf(fc: AreaFC): [number, number, number, number] | null {
  let minX = 180, minY = 90, maxX = -180, maxY = -90, any = false;
  const walk = (c: unknown): void => {
    if (Array.isArray(c) && typeof c[0] === "number") {
      const [x, y] = c as number[];
      minX = Math.min(minX, x); maxX = Math.max(maxX, x);
      minY = Math.min(minY, y); maxY = Math.max(maxY, y);
      any = true;
    } else if (Array.isArray(c)) c.forEach(walk);
  };
  fc.features.forEach((f) => walk((f.geometry as GeoJSON.Polygon).coordinates));
  return any ? [minX, minY, maxX, maxY] : null;
}

export function statusLabel(s: string | null): { text: string; tone: "ok" | "warn" | "bad" } | null {
  if (!s) return null;
  if (s === "observed") return { text: "Quan sát", tone: "ok" };
  if (s === "modeled") return { text: "Ước tính", tone: "warn" };
  if (s === "survey") return { text: "Khảo sát", tone: "ok" };
  if (s === "demo") return { text: "Demo", tone: "bad" };
  return { text: s, tone: "warn" };
}
