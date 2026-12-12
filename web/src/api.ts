import type { AreaFC, Meta, Profile, RankRow, RegionResult } from "./types";

const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function j<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(BASE + path, init);
  if (!r.ok) throw new Error(`${r.status} ${await r.text()}`);
  return r.json();
}

export const api = {
  meta: () => j<Meta>("/meta"),
  areas: () => j<AreaFC>("/areas"),
  profile: (code: string) => j<Profile>(`/areas/${encodeURIComponent(code)}`),
  pois: () => j<GeoJSON.FeatureCollection>("/pois?limit=12000"),
  search: (q: string) =>
    j<{ results: { geo_code: string; name: string; lng: number; lat: number }[] }>(`/search?q=${encodeURIComponent(q)}`),
  count: (polygon: GeoJSON.Polygon) =>
    j<RegionResult>("/regions/count", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ polygon }),
    }),
  rank: (weights: Record<string, number>) =>
    j<{ weights: Record<string, number>; disclaimer: string; results: RankRow[] }>("/rank", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ weights }),
    }),
};
