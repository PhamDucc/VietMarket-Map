import { useEffect, useState } from "react";
import { api } from "./api";
import { CATS, INDICATORS, type Cat, type IndicatorDef, type RegionResult } from "./types";
import { fmt } from "./util";

interface Props {
  indicator: IndicatorDef["id"];
  setIndicator: (i: IndicatorDef["id"]) => void;
  opacity: number;
  setOpacity: (n: number) => void;
  visibleCats: Cat[];
  toggleCat: (c: Cat) => void;
  drawing: boolean;
  draftLen: number;
  closed: boolean;
  region: RegionResult | null;
  regionError: string | null;
  onStartDraw: () => void;
  onFinishDraw: () => void;
  onClearDraw: () => void;
  onPick: (r: { geo_code: string; lng: number; lat: number }) => void;
}

export default function LeftPanel(p: Props) {
  const [q, setQ] = useState("");
  const [results, setResults] = useState<{ geo_code: string; name: string; lng: number; lat: number }[]>([]);

  useEffect(() => {
    if (!q.trim()) { setResults([]); return; }
    const t = setTimeout(() => api.search(q).then((r) => setResults(r.results)).catch(() => setResults([])), 200);
    return () => clearTimeout(t);
  }, [q]);

  return (
    <aside className="panel left" aria-label="Bộ lọc">
      <h1 className="brand">VietMarket Map</h1>
      <p className="tagline">Khu vực nào đáng khảo sát để bán cà phê mang đi?</p>

      <section>
        <label className="field-label" htmlFor="search">Tìm phường, xã</label>
        <input id="search" className="input" placeholder="Ví dụ: Cầu Giấy, hà dong" value={q}
               onChange={(e) => setQ(e.target.value)} autoComplete="off" />
        {results.length > 0 && (
          <ul className="results">
            {results.map((r) => (
              <li key={r.geo_code}>
                <button onClick={() => { p.onPick(r); setQ(""); setResults([]); }}>{r.name}</button>
              </li>
            ))}
          </ul>
        )}
        {q.trim() && results.length === 0 && <p className="hint">Không có địa bàn khớp trong dữ liệu đã nạp.</p>}
      </section>

      <section>
        <h2>Tô màu theo</h2>
        {INDICATORS.map((i) => (
          <label key={i.id} className="radio">
            <input type="radio" name="ind" checked={p.indicator === i.id} onChange={() => p.setIndicator(i.id)} />
            <span>{i.label}<small>{i.unit}</small></span>
          </label>
        ))}
        <label className="field-label" htmlFor="op">Độ trong suốt lớp màu</label>
        <input id="op" type="range" min={0.2} max={1} step={0.05} value={p.opacity}
               onChange={(e) => p.setOpacity(Number(e.target.value))} />
      </section>

      <section>
        <h2>Lớp điểm</h2>
        {CATS.map((c) => (
          <label key={c.id} className="check">
            <input type="checkbox" checked={p.visibleCats.includes(c.id)} onChange={() => p.toggleCat(c.id)} />
            <i style={{ background: c.color }} aria-hidden />
            <span>{c.label}</span>
          </label>
        ))}
      </section>

      <section>
        <h2>Vùng khảo sát</h2>
        <p className="hint">Bấm "Vẽ vùng", chấm các đỉnh trên bản đồ (từ 3 điểm), rồi bấm "Hoàn tất".</p>
        <div className="btn-row">
          {!p.drawing && !p.closed && <button className="btn" onClick={p.onStartDraw}>Vẽ vùng</button>}
          {p.drawing && <button className="btn primary" disabled={p.draftLen < 3} onClick={p.onFinishDraw}>Hoàn tất ({p.draftLen} điểm)</button>}
          {(p.drawing || p.closed) && <button className="btn" onClick={p.onClearDraw}>Xóa vùng</button>}
        </div>
        {p.regionError && <p className="error">{p.regionError}</p>}
        {p.region && (
          <div className="region">
            <dl>
              <dt>Diện tích</dt><dd>{fmt(p.region.area_km2, 1)} km²</dd>
              {CATS.map((c) => (<div key={c.id} className="dl-row"><dt>{c.label}</dt><dd>{p.region!.counts[c.id]}</dd></div>))}
              <dt>Dân số ước tính</dt><dd>{p.region.population_estimate === null ? "chưa có dữ liệu" : "≈ " + fmt(p.region.population_estimate)}</dd>
            </dl>
            <p className="hint">{p.region.population_note}</p>
          </div>
        )}
      </section>
    </aside>
  );
}
