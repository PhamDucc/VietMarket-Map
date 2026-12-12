import { useEffect, useMemo, useState } from "react";
import { api } from "./api";
import LeftPanel from "./LeftPanel";
import MapView, { type FocusReq } from "./MapView";
import { ProfileView, RankView } from "./RightPanel";
import { CATS, INDICATORS, type AreaFC, type Cat, type IndicatorDef, type Meta, type Profile, type RegionResult } from "./types";
import { NO_DATA, classColors, fmt, quantileBreaks, valueOf } from "./util";

const TOKEN = import.meta.env.VITE_WEMAP_TOKEN ?? "";

export default function App() {
  const [meta, setMeta] = useState<Meta | null>(null);
  const [areas, setAreas] = useState<AreaFC | null>(null);
  const [pois, setPois] = useState<GeoJSON.FeatureCollection | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [indicator, setIndicator] = useState<IndicatorDef["id"]>("cafe_density");
  const [opacity, setOpacity] = useState(0.75);
  const [visibleCats, setVisibleCats] = useState<Cat[]>(CATS.map((c) => c.id));
  const [selected, setSelected] = useState<string | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [profileLoading, setProfileLoading] = useState(false);
  const [tab, setTab] = useState<"profile" | "rank">("profile");
  const [focus, setFocus] = useState<FocusReq | null>(null);

  const [drawing, setDrawing] = useState(false);
  const [draft, setDraft] = useState<[number, number][]>([]);
  const [closed, setClosed] = useState(false);
  const [region, setRegion] = useState<RegionResult | null>(null);
  const [regionError, setRegionError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([api.meta(), api.areas(), api.pois()])
      .then(([m, a, p]) => { setMeta(m); setAreas(a); setPois(p); })
      .catch((e) => setLoadError(String(e)));
  }, []);

  useEffect(() => {
    if (!selected) { setProfile(null); return; }
    setProfileLoading(true);
    api.profile(selected).then(setProfile).catch(() => setProfile(null)).finally(() => setProfileLoading(false));
  }, [selected]);

  const ind = INDICATORS.find((i) => i.id === indicator)!;
  const { areasV, breaks, missingCount } = useMemo(() => {
    if (!areas) return { areasV: null, breaks: [] as number[], missingCount: 0 };
    const feats = areas.features.map((f) => ({ ...f, properties: { ...f.properties, v: valueOf(f.properties, indicator) } }));
    const vals = feats.map((f) => f.properties.v).filter((v): v is number => typeof v === "number");
    return { areasV: { ...areas, features: feats } as AreaFC, breaks: quantileBreaks(vals),
             missingCount: feats.length - vals.length };
  }, [areas, indicator]);

  const select = (code: string, fly = false) => {
    setSelected(code);
    setTab("profile");
    if (fly) {
      const f = areas?.features.find((x) => x.properties.geo_code === code);
      if (f) setFocus({ lng: f.properties.lng, lat: f.properties.lat, zoom: 13.5, nonce: Date.now() });
    }
  };

  const finishDraw = () => {
    if (draft.length < 3) return;
    setDrawing(false); setClosed(true); setRegionError(null);
    api.count({ type: "Polygon", coordinates: [[...draft, draft[0]]] })
      .then(setRegion).catch((e) => setRegionError("Không đếm được trong vùng: " + e));
  };
  const clearDraw = () => { setDrawing(false); setClosed(false); setDraft([]); setRegion(null); setRegionError(null); };

  const colors = classColors(breaks.length);
  const digits = indicator === "population" || indicator === "n_cafe" ? 0 : 1;

  return (
    <div className="app">
      <LeftPanel
        indicator={indicator} setIndicator={setIndicator} opacity={opacity} setOpacity={setOpacity}
        visibleCats={visibleCats}
        toggleCat={(c) => setVisibleCats((v) => (v.includes(c) ? v.filter((x) => x !== c) : [...v, c]))}
        drawing={drawing} draftLen={draft.length} closed={closed} region={region} regionError={regionError}
        onStartDraw={() => { clearDraw(); setDrawing(true); }} onFinishDraw={finishDraw} onClearDraw={clearDraw}
        onPick={(r) => select(r.geo_code, true)}
      />

      <main className="stage">
        {meta?.has_demo && (
          <div className="banner" role="alert">
            Đang hiển thị DỮ LIỆU DEMO sinh ngẫu nhiên, không phải số thật. Chạy <code>scripts.load_osm</code> để nạp dữ liệu thật.
          </div>
        )}
        {loadError && <div className="map-error">Không kết nối được API: {loadError}</div>}
        {areas && areas.features.length === 0 && (
          <div className="map-msg">
            <h2>Chưa có dữ liệu địa bàn</h2>
            <p>Chạy lệnh nạp dữ liệu (xem README bước 5), rồi tải lại trang.</p>
          </div>
        )}
        <MapView
          token={TOKEN} areas={areasV} pois={pois} breaks={breaks} selected={selected} opacity={opacity}
          visibleCats={visibleCats} drawing={drawing} draft={draft} closed={closed} focus={focus}
          onSelect={(c) => select(c)} onDrawPoint={(pt) => setDraft((d) => [...d, pt])}
        />
        {areas && areas.features.length > 0 && (
          <div className="legend" aria-label="Chú giải">
            <strong>{ind.label}</strong> <small>({ind.unit})</small>
            <div className="legend-rows">
              {colors.map((c, i) => {
                const lo = i === 0 ? null : breaks[i - 1];
                const hi = i === breaks.length ? null : breaks[i];
                return (
                  <div key={c + i}><i style={{ background: c }} />
                    {lo === null ? `< ${fmt(hi, digits)}` : hi === null ? `≥ ${fmt(lo, digits)}` : `${fmt(lo, digits)} – ${fmt(hi, digits)}`}
                  </div>
                );
              })}
              {missingCount > 0 && <div><i style={{ background: NO_DATA }} />chưa có dữ liệu ({missingCount} địa bàn)</div>}
            </div>
            <p>{ind.note}</p>
            <p>© OpenStreetMap contributors. Số liệu từ dữ liệu mở có thể thiếu hoặc lệch.</p>
          </div>
        )}
      </main>

      <aside className="panel right" aria-label="Hồ sơ và xếp hạng">
        <div className="tabs" role="tablist">
          <button role="tab" aria-selected={tab === "profile"} className={tab === "profile" ? "on" : ""} onClick={() => setTab("profile")}>Hồ sơ khu vực</button>
          <button role="tab" aria-selected={tab === "rank"} className={tab === "rank" ? "on" : ""} onClick={() => setTab("rank")}>Xếp hạng</button>
        </div>
        {tab === "profile" ? <ProfileView profile={profile} loading={profileLoading} />
                           : <RankView meta={meta} selected={selected} onPick={(c) => select(c, true)} />}
      </aside>
    </div>
  );
}
