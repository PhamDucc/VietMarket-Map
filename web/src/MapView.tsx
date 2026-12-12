import { useEffect, useRef, useState } from "react";
import wemapgl from "wemap-gl-js";
import "wemap-gl-js/dist/wemap-gl.css";
import { CATS, type AreaFC, type Cat } from "./types";
import { bboxOf, fillExpression } from "./util";

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const gl: any = wemapgl;
const EMPTY = { type: "FeatureCollection", features: [] } as GeoJSON.FeatureCollection;

export interface FocusReq { lng: number; lat: number; zoom: number; nonce: number }

interface Props {
  token: string;
  areas: AreaFC | null;
  pois: GeoJSON.FeatureCollection | null;
  breaks: number[];
  selected: string | null;
  opacity: number;
  visibleCats: Cat[];
  drawing: boolean;
  draft: [number, number][];
  closed: boolean;
  focus: FocusReq | null;
  onSelect: (code: string) => void;
  onDrawPoint: (p: [number, number]) => void;
}

export default function MapView(p: Props) {
  const el = useRef<HTMLDivElement>(null);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const mapRef = useRef<any>(null);
  const [ready, setReady] = useState(false);
  const [mapError, setMapError] = useState<string | null>(null);
  const latest = useRef(p);
  latest.current = p;
  const fitted = useRef(false);

  // --- thêm nguồn + lớp (gọi lại sau mỗi lần đổi style, vì style mới không chứa lớp của ứng dụng)
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const ensure = (map: any) => {
    if (!map.getSource("areas")) {
      map.addSource("areas", { type: "geojson", data: EMPTY });
      map.addLayer({ id: "areas-fill", type: "fill", source: "areas",
        paint: { "fill-color": "#E3E7E8", "fill-opacity": 0.7 } });
      map.addLayer({ id: "areas-line", type: "line", source: "areas",
        paint: { "line-color": "#5B6B73", "line-width": 1 } });
      map.addLayer({ id: "areas-selected", type: "line", source: "areas",
        paint: { "line-color": "#1F2A30", "line-width": 3 }, filter: ["==", ["get", "geo_code"], ""] });
    }
    if (!map.getSource("pois")) {
      map.addSource("pois", { type: "geojson", data: EMPTY });
      map.addLayer({ id: "pois-circle", type: "circle", source: "pois",
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 10, 2, 15, 6],
          "circle-color": ["match", ["get", "category"], ...CATS.flatMap((c) => [c.id, c.color]), "#64748B"],
          "circle-stroke-width": 1, "circle-stroke-color": "#FFFFFF",
        } });
    }
    if (!map.getSource("draw")) {
      map.addSource("draw", { type: "geojson", data: EMPTY });
      map.addLayer({ id: "draw-fill", type: "fill", source: "draw", filter: ["==", ["geometry-type"], "Polygon"],
        paint: { "fill-color": "#2F6DA3", "fill-opacity": 0.18 } });
      map.addLayer({ id: "draw-line", type: "line", source: "draw",
        paint: { "line-color": "#2F6DA3", "line-width": 2.5, "line-dasharray": [2, 1] } });
      map.addLayer({ id: "draw-pts", type: "circle", source: "draw", filter: ["==", ["geometry-type"], "Point"],
        paint: { "circle-radius": 4, "circle-color": "#FFFFFF", "circle-stroke-color": "#2F6DA3", "circle-stroke-width": 2 } });
    }
  };

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const setAreas = (map: any) => map.getSource("areas")?.setData(latest.current.areas ?? EMPTY);
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const setPaint = (map: any) => {
    if (!map.getLayer("areas-fill")) return;
    map.setPaintProperty("areas-fill", "fill-color", fillExpression(latest.current.breaks));
    map.setPaintProperty("areas-fill", "fill-opacity", latest.current.opacity);
    map.setFilter("areas-selected", ["==", ["get", "geo_code"], latest.current.selected ?? ""]);
  };
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const setPois = (map: any) => {
    map.getSource("pois")?.setData(latest.current.pois ?? EMPTY);
    if (map.getLayer("pois-circle"))
      map.setFilter("pois-circle", ["in", ["get", "category"], ["literal", latest.current.visibleCats]]);
  };
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const setDraw = (map: any) => {
    const { draft, closed } = latest.current;
    const feats: GeoJSON.Feature[] = draft.map((c) => ({ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: c } }));
    if (draft.length >= 2)
      feats.push({ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: closed ? [...draft, draft[0]] : draft } });
    if (closed && draft.length >= 3)
      feats.push({ type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [[...draft, draft[0]]] } });
    map.getSource("draw")?.setData({ type: "FeatureCollection", features: feats });
  };

  useEffect(() => {
    if (!p.token || !el.current || mapRef.current) return;
    let map;
    try {
      map = new gl.Map({
        accessToken: p.token,
        container: el.current,
        center: [105.8, 21.0],
        zoom: 11,
      });
    } catch (e) {
      setMapError(String(e));
      return;
    }
    mapRef.current = map;
    try {
      map.addControl(new gl.NavigationControl(), "bottom-right");
      map.addControl(new gl.ScaleControl(), "bottom-left");
      map.addControl(new gl.WeStyleSelector(), "bottom-right");
      map.addControl(new gl.WeGeocoder({ provider: gl.weGeoCoderProvider({ version: 2 }), placeholder: "Tìm địa chỉ..." }), "top-left");
    } catch (e) {
      console.warn("Không thêm được plugin WeMap:", e);
    }
    map.on("error", (ev: { error?: { message?: string; status?: number } }) => {
      if (ev?.error?.status === 401) setMapError("WeMap trả về 401: token thiếu hoặc không hợp lệ.");
    });
    map.on("style.load", () => {
      ensure(map); setAreas(map); setPaint(map); setPois(map); setDraw(map);
      setReady(true);
    });
    const popup = new gl.Popup({ closeButton: false, closeOnClick: false, offset: 8 });
    map.on("mousemove", "areas-fill", (e: { lngLat: unknown; features?: { properties: { name: string } }[] }) => {
      if (latest.current.drawing) return;
      map.getCanvas().style.cursor = "pointer";
      const div = document.createElement("div");
      div.textContent = e.features?.[0]?.properties.name ?? "";
      div.style.fontWeight = "600";
      popup.setLngLat(e.lngLat).setDOMContent(div).addTo(map);
    });
    map.on("mouseleave", "areas-fill", () => {
      map.getCanvas().style.cursor = latest.current.drawing ? "crosshair" : "";
      popup.remove();
    });
    map.on("click", "areas-fill", (e: { features?: { properties: { geo_code: string } }[] }) => {
      if (latest.current.drawing) return;
      const f = e.features?.[0];
      if (f) latest.current.onSelect(f.properties.geo_code);
    });
    map.on("click", (e: { lngLat: { lng: number; lat: number } }) => {
      if (latest.current.drawing) latest.current.onDrawPoint([e.lngLat.lng, e.lngLat.lat]);
    });
    return () => {
      map.remove();
      mapRef.current = null;
      setReady(false);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [p.token]);

  useEffect(() => { if (ready) setAreas(mapRef.current); }, [ready, p.areas]);
  useEffect(() => {
    if (!ready || !p.areas || fitted.current) return;
    const b = bboxOf(p.areas);
    if (b) {
      mapRef.current.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 40, duration: 0 });
      fitted.current = true;
    }
  }, [ready, p.areas]);
  useEffect(() => { if (ready) setPaint(mapRef.current); }, [ready, p.breaks, p.opacity, p.selected, p.areas]);
  useEffect(() => { if (ready) setPois(mapRef.current); }, [ready, p.pois, p.visibleCats]);
  useEffect(() => { if (ready) setDraw(mapRef.current); }, [ready, p.draft, p.closed]);
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.getCanvas().style.cursor = p.drawing ? "crosshair" : "";
    if (p.drawing) map.doubleClickZoom.disable(); else map.doubleClickZoom.enable();
  }, [p.drawing, ready]);
  useEffect(() => {
    if (ready && p.focus) mapRef.current.flyTo({ center: [p.focus.lng, p.focus.lat], zoom: p.focus.zoom, essential: true });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [p.focus?.nonce]);

  if (!p.token)
    return (
      <div className="map-msg">
        <h2>Chưa có token WeMap</h2>
        <p>Bản đồ cần một WeMap Access Token. Mở file <code>.env</code> ở thư mục gốc, điền
          <code> WEMAP_ACCESS_TOKEN=...</code> rồi chạy lại <code>docker compose up -d --force-recreate web</code>.</p>
      </div>
    );
  return (
    <>
      <div ref={el} className="map-canvas" />
      {mapError && <div className="map-error">{mapError}</div>}
    </>
  );
}
