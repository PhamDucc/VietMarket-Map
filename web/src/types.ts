export type Cat = "cafe" | "education" | "office" | "transit";

export interface AreaProps {
  geo_code: string;
  name: string;
  area_km2: number;
  lng: number;
  lat: number;
  n_cafe: number;
  n_education: number;
  n_office: number;
  n_transit: number;
  n_poi: number;
  n_verified: number;
  population: number | null;
  pop_status: string | null;
  pop_period: string | null;
  cafe_density: number | null;
  anchor_density: number | null;
  v?: number | null; // giá trị chỉ số đang tô màu (gán phía client)
}

export interface AreaFeature {
  type: "Feature";
  geometry: GeoJSON.Geometry;
  properties: AreaProps;
}
export interface AreaFC {
  type: "FeatureCollection";
  features: AreaFeature[];
}

export interface Profile extends AreaProps {
  level: string;
  geography_version: string | null;
  pop_source: string | null;
  demand_index: number | null;
  notes: string[];
  sources: { source_id: string; name: string; license: string; geo_level: string; url: string | null }[];
}

export interface Meta {
  n_areas: number;
  n_pois: number;
  n_population: number;
  has_demo: boolean;
  weights: Record<string, number>;
  weight_labels: Record<string, string>;
  sources: { source_id: string; name: string; license: string; geo_level: string; note: string | null }[];
}

export interface RankRow {
  geo_code: string;
  name: string;
  score: number;
  rank: number;
  rank_default: number;
  rank_change: number;
  confidence: number;
  confidence_label: string;
  recommendation: string;
  contributions: Record<string, number>;
  base: number;
  missing: string[];
  flags: string[];
  raw: Record<string, number | null>;
}

export interface RegionResult {
  counts: Record<Cat, number>;
  area_km2: number | null;
  population_estimate: number | null;
  population_note: string;
  wards_touched: number;
}

export interface IndicatorDef {
  id: "population" | "cafe_density" | "anchor_density" | "n_cafe";
  label: string;
  unit: string;
  note: string;
}

export const INDICATORS: IndicatorDef[] = [
  { id: "population", label: "Dân số", unit: "người", note: "Số tuyệt đối; chỉ hiện khi đã nạp dữ liệu dân số." },
  { id: "cafe_density", label: "Mật độ quán cà phê", unit: "quán/km²", note: "Tỷ lệ theo diện tích; từ dữ liệu mở OSM, có thể thiếu quán." },
  { id: "anchor_density", label: "Mật độ trường, văn phòng, giao thông", unit: "điểm/km²", note: "Tỷ lệ theo diện tích; chỉ báo tiếp cận." },
  { id: "n_cafe", label: "Số quán cà phê", unit: "quán", note: "Số tuyệt đối; phường lớn sẽ có số cao hơn." },
];

export const CATS: { id: Cat; label: string; color: string }[] = [
  { id: "cafe", label: "Quán cà phê (đối thủ)", color: "#B4532A" },
  { id: "education", label: "Trường học", color: "#2F6DA3" },
  { id: "office", label: "Văn phòng", color: "#4F7A3A" },
  { id: "transit", label: "Bến xe, trạm", color: "#7A5EA8" },
];

export const WEIGHT_KEYS = ["size", "access", "demand", "competition"] as const;
