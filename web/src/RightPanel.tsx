import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import { WEIGHT_KEYS, type Meta, type Profile, type RankRow } from "./types";
import { fmt, statusLabel } from "./util";

const WEIGHT_SHORT: Record<string, string> = {
  size: "Quy mô khách", access: "Tiếp cận", demand: "Bằng chứng nhu cầu", competition: "Cạnh tranh (trừ điểm)",
};

function Badge({ s }: { s: string | null }) {
  const l = statusLabel(s);
  return l ? <span className={`badge ${l.tone}`}>{l.text}</span> : null;
}

export function ProfileView({ profile, loading }: { profile: Profile | null; loading: boolean }) {
  if (loading) return <p className="hint">Đang tải hồ sơ...</p>;
  if (!profile) return <div className="empty"><p>Chọn một phường trên bản đồ hoặc trong ô tìm kiếm để xem hồ sơ.</p></div>;
  const verified = profile.n_poi ? Math.round((100 * profile.n_verified) / profile.n_poi) : 0;
  return (
    <div className="profile">
      <h2>{profile.name}</h2>
      <p className="meta">Mã địa bàn {profile.geo_code} · địa giới {profile.geography_version ?? "không rõ"}</p>
      <dl className="stats">
        <div className="dl-row"><dt>Dân số</dt>
          <dd>{profile.population === null ? <span className="nodata">chưa có dữ liệu</span> :
            <>{fmt(profile.population)} <small>({profile.pop_period})</small> <Badge s={profile.pop_status} /></>}</dd></div>
        <div className="dl-row"><dt>Diện tích</dt><dd>{fmt(profile.area_km2, 1)} km²</dd></div>
        <div className="dl-row"><dt>Quán cà phê</dt><dd>{profile.n_cafe} <small>({fmt(profile.cafe_density, 1)} quán/km²)</small></dd></div>
        <div className="dl-row"><dt>Trường học</dt><dd>{profile.n_education}</dd></div>
        <div className="dl-row"><dt>Văn phòng</dt><dd>{profile.n_office}</dd></div>
        <div className="dl-row"><dt>Bến xe, trạm</dt><dd>{profile.n_transit}</dd></div>
        <div className="dl-row"><dt>Điểm đã xác minh thực địa</dt><dd>{profile.n_verified}/{profile.n_poi} <small>({verified}%)</small></dd></div>
        <div className="dl-row"><dt>Khảo sát nhu cầu</dt><dd>{profile.demand_index === null ? <span className="nodata">chưa có dữ liệu</span> : fmt(profile.demand_index, 1)}</dd></div>
      </dl>
      {profile.notes.length > 0 && (
        <ul className="notes">{profile.notes.map((n) => <li key={n}>{n}</li>)}</ul>
      )}
      <h3>Nguồn dữ liệu</h3>
      <ul className="sources">
        {profile.sources.map((s) => (
          <li key={s.source_id}><strong>{s.name}</strong><br /><small>Cấp {s.geo_level} · {s.license}</small></li>
        ))}
      </ul>
    </div>
  );
}

interface RankProps {
  meta: Meta | null;
  selected: string | null;
  onPick: (code: string) => void;
}

export function RankView({ meta, selected, onPick }: RankProps) {
  const [weights, setWeights] = useState<Record<string, number>>({});
  const [rows, setRows] = useState<RankRow[]>([]);
  const [disclaimer, setDisclaimer] = useState("");
  const [open, setOpen] = useState<string | null>(null);
  const [pins, setPins] = useState<string[]>([]);
  const [err, setErr] = useState<string | null>(null);
  const init = useRef(false);

  useEffect(() => {
    if (meta && !init.current) { setWeights(meta.weights); init.current = true; }
  }, [meta]);

  useEffect(() => {
    if (!init.current) return;
    const t = setTimeout(() => {
      api.rank(weights).then((r) => { setRows(r.results); setDisclaimer(r.disclaimer); setErr(null); })
        .catch((e) => setErr(String(e)));
    }, 250);
    return () => clearTimeout(t);
  }, [weights, meta]);

  const togglePin = (code: string) =>
    setPins((p) => (p.includes(code) ? p.filter((c) => c !== code) : p.length >= 5 ? p : [...p, code]));
  const pinned = rows.filter((r) => pins.includes(r.geo_code));
  const label = (k: string) => meta?.weight_labels?.[k] ?? k;

  return (
    <div className="rank">
      <h2>Xếp hạng khu vực</h2>
      <p className="hint">{disclaimer || "Điểm cơ hội thử nghiệm: kéo thanh trượt để đổi trọng số và xem thứ hạng thay đổi."}</p>
      <div className="weights">
        {WEIGHT_KEYS.map((k) => (
          <label key={k} title={label(k)}>
            <span>{WEIGHT_SHORT[k]}<b>{weights[k] ?? 0}</b></span>
            <input type="range" min={0} max={60} step={5} value={weights[k] ?? 0}
                   onChange={(e) => setWeights((w) => ({ ...w, [k]: Number(e.target.value) }))} />
          </label>
        ))}
        <button className="btn small" onClick={() => meta && setWeights(meta.weights)}>Về trọng số mặc định</button>
      </div>
      {err && <p className="error">{err}</p>}
      <ol className="rank-list">
        {rows.map((r) => (
          <li key={r.geo_code} className={r.geo_code === selected ? "active" : ""}>
            <div className="rank-head">
              <span className="pos">{r.rank}</span>
              <button className="name" onClick={() => onPick(r.geo_code)}>{r.name}</button>
              <span className="score">{r.score}</span>
              <span className={`conf ${r.confidence_label === "cao" ? "ok" : r.confidence_label === "thấp" ? "bad" : "warn"}`}
                    title={`Độ tin cậy ${Math.round(r.confidence * 100)}%`}>tin cậy {r.confidence_label}</span>
            </div>
            <div className="rank-sub">
              <span>{r.recommendation}</span>
              {r.rank_change !== 0 && <span className="delta">{r.rank_change > 0 ? "▲" : "▼"} {Math.abs(r.rank_change)} so với mặc định</span>}
              <button className="link" onClick={() => setOpen(open === r.geo_code ? null : r.geo_code)}>
                {open === r.geo_code ? "Ẩn lý do" : "Vì sao?"}
              </button>
              <label className="pin"><input type="checkbox" checked={pins.includes(r.geo_code)} onChange={() => togglePin(r.geo_code)} /> so sánh</label>
            </div>
            {open === r.geo_code && (
              <div className="why">
                <ul>
                  {Object.entries(r.contributions).map(([k, v]) => (
                    <li key={k}><span>{label(k)}</span><b className={v < 0 ? "neg" : "up"}>{v > 0 ? "+" : ""}{v} điểm</b></li>
                  ))}
                  {r.missing.map((k) => (<li key={k} className="missing"><span>{label(k)}</span><b>thiếu dữ liệu</b></li>))}
                </ul>
                {r.flags.length > 0 && <ul className="flags">{r.flags.map((f) => <li key={f}>{f}</li>)}</ul>}
              </div>
            )}
          </li>
        ))}
      </ol>
      {pinned.length >= 2 && (
        <div className="compare">
          <h3>So sánh {pinned.length} khu vực</h3>
          <table>
            <thead><tr><th></th>{pinned.map((r) => <th key={r.geo_code}>{r.name}</th>)}</tr></thead>
            <tbody>
              <tr><td>Hạng</td>{pinned.map((r) => <td key={r.geo_code}>{r.rank}</td>)}</tr>
              <tr><td>Điểm</td>{pinned.map((r) => <td key={r.geo_code}>{r.score}</td>)}</tr>
              <tr><td>Tin cậy</td>{pinned.map((r) => <td key={r.geo_code}>{r.confidence_label}</td>)}</tr>
              <tr><td>Dân số</td>{pinned.map((r) => <td key={r.geo_code}>{fmt(r.raw.size)}</td>)}</tr>
              <tr><td>Tiếp cận /km²</td>{pinned.map((r) => <td key={r.geo_code}>{fmt(r.raw.access, 1)}</td>)}</tr>
              <tr><td>Quán cà phê /km²</td>{pinned.map((r) => <td key={r.geo_code}>{fmt(r.raw.competition, 1)}</td>)}</tr>
            </tbody>
          </table>
        </div>
      )}
      {pins.length === 1 && <p className="hint">Chọn thêm ít nhất một khu vực (tối đa 5) để so sánh.</p>}
    </div>
  );
}
