"use strict";
const $ = (id) => document.getElementById(id);
const fmt = (n) => (n == null ? "—" : typeof n === "number" ? n.toLocaleString("vi-VN") : n);
const fold = (s) =>
  s
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replaceAll("đ", "d");
const el = (tag, content, cls) => {
  const n = document.createElement(tag);
  if (content != null) n.textContent = content;
  if (cls) n.className = cls;
  return n;
};
function button(text, fn, on) {
  const n = el("button", text, "btn small");
  n.type = "button";
  n.onclick = fn;
  if (on != null) n.setAttribute("aria-pressed", on);
  return n;
}
function table(where, labels, lines) {
  const out = el("table"),
    head = out.createTHead().insertRow();
  for (const label of labels) head.append(el("th", label));
  const body = out.createTBody();
  for (const line of lines) {
    const tr = body.insertRow();
    for (const cell of line) tr.insertCell().append(cell instanceof Node ? cell : fmt(cell));
  }
  $(where).replaceChildren(lines.length ? out : el("p", "Chưa có dữ liệu phù hợp.", "empty"));
}
function notify(msg, error = false) {
  $("status").textContent = msg;
  $("status").className = error ? "error" : "";
}
function run(fn) {
  return async (e) => {
    e?.preventDefault();
    try {
      await fn();
    } catch (err) {
      notify(err.message, true);
    }
  };
}
let pending = 0;
function busy(delta) {
  pending += delta;
  document.body.classList.toggle("loading", pending > 0);
}
async function request(path, payload) {
  busy(1);
  try {
    return await send(path, payload);
  } catch (err) {
    if (err instanceof TypeError) throw Error("Không kết nối được máy chủ. Kiểm tra rồi bấm Cập nhật dữ liệu.");
    throw err;
  } finally {
    busy(-1);
  }
}
async function send(path, payload) {
  const r = await fetch(
    "/api/v1/studio/" + path,
    payload
      ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) }
      : { cache: "no-store" },
  );
  if (!r.ok) {
    let msg;
    try {
      msg = (await r.json()).detail;
    } catch {}
    throw Error(
      msg?.message ? msg.message : typeof msg === "string" ? msg : "Kiểm tra dữ liệu đầu vào và kết nối máy chủ (" + r.status + ").",
    );
  }
  return path === "report" ? r.blob() : r.json();
}
const prefix = "vmm.studio.v1.";
function get(k, fallback) {
  try {
    return JSON.parse(localStorage.getItem(prefix + k)) ?? fallback;
  } catch {
    return fallback;
  }
}
function put(k, x) {
  try {
    localStorage.setItem(prefix + k, JSON.stringify(x));
  } catch {
    throw Error("Không thể lưu trên trình duyệt. Kiểm tra dung lượng và quyền lưu trữ.");
  }
}
// ---------- liên kết từ bản đồ: /studio#<tab>&ward=…&cell=…&site=lng,lat,tên&category=… ----------
// Lựa chọn nằm sau dấu # nên tọa độ không gửi lên máy chủ. cells.js, coffee.js cũng đọc LINK.
const LINK = (() => {
  const [target, ...rest] = location.hash.slice(1).split("&");
  const q = new URLSearchParams(rest.join("&"));
  const sites = q.getAll("site").map((s) => {
    const [, lng, lat, name] = s.match(/^([\d.]+),([\d.]+)(?:,(.*))?$/) || [];
    return { name: (name || "").slice(0, 64), lng: Number(lng), lat: Number(lat) };
  }).filter((s) => s.lng >= 104 && s.lng <= 107 && s.lat >= 20 && s.lat <= 22).slice(0, 8);
  return { target, sites, wards: q.getAll("ward").filter((w) => /^[\w-]{1,20}$/.test(w)),
    cell: /^[\w-]{1,40}$/.test(q.get("cell")) ? q.get("cell") : "",
    category: [...$("category").options].some((o) => o.value === q.get("category")) ? q.get("category") : "cafe" };
})();
/** Nút của tab chứa phần tử có mã id (chính tab đó hoặc một phần bên trong, như #menu). */
function tabOf(id) {
  const node = id ? $(id) : null;
  return node && [...document.querySelectorAll("[data-tab]")].find((b) => $(b.dataset.tab).contains(node));
}
/** Liên kết mở bản đồ đúng chỗ; map.js đọc ở openLink(). */
function mapLink(text, params, cls = "") {
  const a = el("a", text, cls);
  a.href = "/#" + new URLSearchParams(params);
  return a;
}
let data,
  study = { category: LINK.category },
  chosen = new Set(LINK.wards),
  sequence = 0,
  comparison = null,
  companyPage = 0,
  companiesLoaded = false;
const category = () => $("category").value;
const supply = () => category()==="cafe" ? $("market-source").value : "osm";
const sourceName = v=>({osm:"OSM",merged:"Hợp nhất",strict:"Lọc nghi trùng"})[v||"osm"];
const sumOutlets = o=>o ? Object.values(o).reduce((a,b)=>a+b,0):null;
function tab(name) {
  if (data) notify("Hà Nội, " + data.wards.length + " xã, phường");
  for (const b of document.querySelectorAll("[data-tab]")) {
    const active = b.dataset.tab === name;
    b.setAttribute("aria-pressed", active);
    $(b.dataset.tab).hidden = !active;
    if (active) b.scrollIntoView({ block: "nearest", inline: "nearest" });
  }
  // Tải lại trang hoặc bấm Quay lại từ bản đồ thì vẫn ở tab này
  if (tabOf(location.hash.slice(1).split("&")[0])?.dataset.tab !== name) history.replaceState(null, "", "#" + name);
  if (name === "review" && !companiesLoaded) run(loadCompanies)();
  if (name === "alerts") showAlerts();
  if (name === "sites") openSiteMap();
}
document.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => tab(b.dataset.tab)));
function pick(code) {
  if (chosen.has(code)) chosen.delete(code);
  else chosen.add(code);
  renderWards();
}
$("clear").onclick = () => {
  chosen.clear();
  renderWards();
};
function pickedName(r) {
  const cell = el("span", r.name),
    drop = button("Bỏ", () => pick(r.ward));
  drop.setAttribute("aria-label", "Bỏ " + r.name + " khỏi so sánh");
  cell.append(drop, mapLink("Hồ sơ trên bản đồ", { ward: r.ward }));
  return cell;
}
function renderWards() {
  if (!data) return;
  const term = fold($("search").value.trim()),
    key = $("metric").value;
  const rows = data.wards
    .filter((r) => fold(r.name + " " + r.ward).includes(term))
    .sort((a, b) => (b[key] ?? -1) - (a[key] ?? -1));
  const chart = $("bars");
  chart.replaceChildren();
  for (const r of rows.filter((r) => r[key] != null).slice(0, 8)) {
    const b = button("", () => pick(r.ward), chosen.has(r.ward));
    b.className = "bar";
    b.title = r.name + ": " + fmt(r[key]);
    const track = el("i"),
      bar = el("b");
    bar.style.width = (100 * r[key]) / (rows[0][key] || 1) + "%";
    track.append(bar);
    b.append(el("span", r.name), track, el("span", fmt(r[key])));
    chart.append(b);
  }
  if (!chart.childElementCount)
    chart.append(
      el(
        "p",
        key === "with_orders" ? "Nhập tổng đơn theo tháng ở mục Nhu cầu và giá." : "Không tìm thấy địa bàn.",
        "empty",
      ),
    );
  const selected = data.wards
    .filter((r) => chosen.has(r.ward))
    .sort((a, b) => (a.per_10k ?? Infinity) - (b.per_10k ?? Infinity));
  if (selected.length)
    table(
      "picked",
      ["Địa bàn", "Cùng ngành", "Trên 10.000 dân", "Trên km²", "Chỉ số nhu cầu"],
      selected.map((r) => [
        pickedName(r),
        r.competitors,
        r.per_10k,
        r.per_km2,
        r.demand,
      ]),
    );
  else
    $("picked").replaceChildren(
      el(
        "p",
        "Chọn ít nhất hai địa bàn ở danh sách bên cạnh hoặc bảng bên dưới để so mật độ điểm cùng ngành.",
        "empty",
      ),
    );
  $("mapCompare").hidden = selected.length < 2;
  $("mapCompare").href = mapLink("", { compare: selected.map((r) => r.ward) }).href;
  $("areaTitle").textContent = rows.length + " xã, phường" + (selected.length ? ", " + selected.length + " đã chọn" : "");
  $("scope").textContent = selected.length
    ? "Gồm " + selected.length + " địa bàn đã chọn"
    : "Gồm toàn bộ địa bàn. Chọn địa bàn ở Tổng quan để thu hẹp.";
  table(
    "areas",
    ["Mã", "Địa bàn", "Dân số", "Điểm OSM", "Cùng ngành", "Cùng ngành trên 10.000 dân", "Cùng ngành trên km²", "Chỉ số nhu cầu", "Cơ hội", "Đơn hàng", "Kết hợp đơn"],
    rows.map((r) => [
      r.ward,
      button(r.name, () => pick(r.ward), chosen.has(r.ward)),
      r.population,
      r.pois,
      r.competitors,
      r.per_10k,
      r.per_km2,
      r.demand,
      r.opportunity,
      r.orders,
      r.with_orders,
    ]),
  );
}
$("search").oninput = renderWards;
$("metric").onchange = renderWards;
function renderSignal() {
  const r = data?.wards.find((r) => r.ward === $("ward").value);
  if (!r) return;
  const details=$("insight");
  const a=el("a","Xem địa bàn trên bản đồ","btn small");
  a.href="/?layer=coverage&companies=off&ward="+r.ward+"&supply="+(study.supply||"osm");
  details.replaceChildren(el("h3",r.advice),
    el("p",(r.audience||"Chưa xác định nhóm khách")+" · "+r.confidence),
    el("p",fmt(r.competitors)+" điểm cùng ngành · "+sourceName(study.supply)+" · Chênh lệch theo dân số "+fmt(r.gap)+"."),
    el("p",fmt(sumOutlets(r.outlets))+" bản ghi kinh doanh tổng hợp. Mật độ điểm không đo lượng khách."),a);
  if(study.category==="cafe"){
    const price=Number($("price").value);
    const menu=(data.prices?.groups||[]).flatMap(g=>g.items);
    const options=menu.filter(i=>price>0 && i.vnd<=price).sort((a,b)=>b.vnd-a.vnd);
    details.append(el("p",!price?"Nhập giá dự kiến để đối chiếu đồ uống mẫu.":options.length?
      "Gợi ý thử nghiệm theo ngân sách · "+options[0].product+" ("+fmt(options[0].vnd)+" đ), "+options.length+" món phù hợp. Giá niêm yết không đo mức sẵn lòng chi trả.":"Chưa có món mẫu trong ngân sách này."));
  }
  const box = $("signals");
  box.replaceChildren(
    el("strong", r.demand == null ? "Chưa có dữ liệu" : fmt(r.demand)),
    el("span", r.demand == null ? "" : "trên thang 100"),
    el("p", r.sensitivity
      ? "Nếu trọng số dân số là 40% hoặc 80%, chỉ số lần lượt là " +
        fmt(r.sensitivity.population_40) + " và " + fmt(r.sensitivity.population_80) +
        ". Phần còn lại tính theo điểm bổ trợ."
      : "Thiếu dân số hoặc điểm bổ trợ để so sánh các trọng số."),
  );
  const list = el("dl");
  for (const [key, n] of [
    ["Chỉ số kết hợp đơn hàng", r.with_orders == null ? "chưa có dữ liệu" : fmt(r.with_orders)],
    ...Object.entries(r.segments || {}).map(([key, n]) => [key, fmt(n) + " điểm bổ trợ"]),
  ]) {
    const line = el("div", null, "dl-row");
    line.append(el("dt", key), el("dd", n));
    list.append(line);
  }
  box.append(list, mapLink("Xem hồ sơ trên bản đồ", { ward: r.ward }));
}
$("ward").onchange = ()=>{
  renderSignal();
  const cafe=$("coffee-ward");
  if(cafe?.options.length && cafe.value!==$("ward").value){
    cafe.value=$("ward").value;
    cafe.dispatchEvent(new Event("change"));
  }
};
function renderPrices() {
  $("menu").hidden = !data?.prices;
  if (!data?.prices) return;
  const price = $("price").valueAsNumber;
  const items = data.prices.groups.flatMap((g) => g.items).sort((a, b) => a.vnd - b.vnd);
  const families = { black_coffee: "Cà phê đen", milk_coffee: "Cà phê sữa",
    bac_xiu: "Bạc xỉu", milk_coffee_special: "Cà phê sữa đặc biệt" };
  table("price-groups",
    ["Nhóm món", "Số mẫu", "Thấp nhất (đ)", "Trung vị (đ)", "Cao nhất (đ)", "Số món ≤ giá dự kiến"],
    data.prices.groups.map((g) => [
      families[g.family] || g.family, g.sample_size, g.min_vnd, g.median_vnd, g.max_vnd,
      price > 0 ? g.items.filter((item) => item.vnd <= price).length : null,
    ]));
  table(
    "prices",
    ["Thương hiệu", "Sản phẩm", "Giá (đ)", "Chênh lệch (đ)", "Ngày tra"],
    items.map((x) => {
      const link = el("a", x.brand);
      link.href = x.url;
      link.target = "_blank";
      link.rel = "noreferrer noopener";
      return [link, x.product, x.vnd, price > 0 ? x.vnd - price : null,
        String(x.checked_on ?? "").split("-").reverse().join("/") || null];
    }),
  );
}
$("price").oninput = ()=>{renderPrices();renderSignal();};
async function refresh(next = study) {
  next={...next,supply:next.category==="cafe"?supply():"osm"};
  const token = ++sequence;
  notify("Đang tổng hợp thị trường…");
  let result;
  try {
    result = await request("dashboard", next);
  } catch (err) {
    if (sequence !== token) return;
    $("market-source").value=study.supply||"osm";
    $("category").value = study.category;
    throw err;
  }
  if (sequence !== token) return;
  $("category").value = next.category;
  $("market-source").disabled=next.category!=="cafe";
  $("market-source").value=next.supply;
  if(next.supply!==study.supply) invalidate();
  if (next.category !== study.category) {
    $("csv").value = "";
    $("period").value = "";
    $("price").value = "";
    invalidate();
  }
  study = next;
  data = result;
  table("gaps",["Địa bàn","Thiếu so với mức chung","Dân/km²","Kinh doanh/10.000 dân","Ăn uống","Bán lẻ","Danh bạ, dịch vụ","Nhận định"],
    [...data.wards].sort((a,b)=>(b.gap??-Infinity)-(a.gap??-Infinity)).map(r=>[
      button(r.name,()=>{tab("demand"); $("ward").value=r.ward; $("ward").dispatchEvent(new Event("change"));}),
      r.gap,r.density,r.outlets_per_10k,...["food","retail","business"].map(k=>r.outlets?r.outlets[k]||0:null),r.advice]));
  const rows = data.wards,
    known = new Set(rows.map((r) => r.ward));
  chosen.forEach((code) => known.has(code) || chosen.delete(code));  // mã lạ trong liên kết
  const total = (k) => rows.reduce((s, r) => s + (r[k] || 0), 0);
  $("summary").replaceChildren(
    ...[
      ["Địa bàn", rows.length],
      ["Dân số năm 2025", total("population")],
      ["Điểm OSM trong địa bàn", total("pois")],
      ["Điểm cùng ngành · "+sourceName(study.supply), total("competitors")],
    ].map(([label, n]) => {
      const tile = el("div", null, "tile");
      tile.append(el("dt", label), el("dd", fmt(n)));
      return tile;
    }),
  );
  $("method").textContent = data.method+" Điểm cơ hội bằng chỉ số nhu cầu chia cho (1 + đối thủ/10.000 dân). Khi thiếu dữ liệu, không suy ra đây là thị trường trống. Nguồn đối thủ · "+sourceName(study.supply)+". Chỉ số nhu cầu dựa trên dân số và điểm bổ trợ, không đổi theo số đối thủ. Các mốc gần nhau có thể là cửa hàng riêng biệt.";
  const validation = data.validation;
  $("validation").textContent = validation.n + " / " + rows.length + " địa bàn đủ dữ liệu. " +
    (validation.rho == null ? "" : "Spearman = " + validation.rho.toLocaleString("vi-VN", { maximumFractionDigits: 4 }) + ". ") +
    validation.note;
  const ward = $("ward").value || new URLSearchParams(location.search).get("ward");
  $("ward").replaceChildren(...rows.map((r) => new Option(r.name + " · " + r.ward, r.ward)));
  if (rows.some((r) => r.ward === ward)) $("ward").value = ward;
  $("orderNote").textContent = data.coverage
    ? data.coverage +
      " địa bàn có dữ liệu đơn trong tháng " +
      data.period +
      (data.comparable
        ? ". Đổi ngành sẽ xóa mẫu."
        : ". Cần từ hai địa bàn đủ dữ liệu và tối thiểu một đơn trong mẫu để so sánh.")
    : "Chưa có giao dịch. Chỉ nhập số tổng hợp, không nhập thông tin khách hàng.";
  renderWards();
  renderSignal();
  renderPrices();
  try {
    checkAlerts();
    showAlerts();
  } catch (error) {
    notify(error.message, true);
    return;
  }
  notify(
    (data.complete ? "Đủ 126 xã, phường" : "Dữ liệu chưa đầy đủ") +
      ". Ngành " +
      $("category").selectedOptions[0].text.toLowerCase() +
      ". Cập nhật lúc " +
      new Date().toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" }),
  );
}
$("market-source").onchange=run(()=>refresh());
$("source-check").addEventListener("toggle",run(async()=>{
  if(!$("source-check").open)return;
  const note=$("source-info");
  note.textContent="Đang kiểm tra độ phủ…";
  const read=async path=>{
    const response=await fetch("/api/v1/"+path);
    if(!response.ok)throw Error("Thiếu dữ liệu "+path);
    return response.json();
  };
  try{
    const [geo,quality,ranking,market]=await Promise.all(["regions/coverage","data/quality","scoring/secondary","expansion/summary"].map(read));
    const c=market.coverage;
    note.textContent=[
      "Trên "+geo.wards+" địa bàn có "+geo.with_population+" nơi có dân số, "+geo.with_pois+" có POI và "+geo.with_roads+" có đường.",
      fmt(quality.summary.active_sites)+" hồ sơ đang dùng, "+fmt(quality.summary.shadowed)+" hồ sơ bị che trùng.",
      c?fmt(c.display)+" hồ sơ có mốc, "+fmt(c.verified)+" đã duyệt, "+fmt(c.active-c.display)+" chưa có mốc.":"",
      "Xếp hạng OSM độc lập · "+ranking.eligible_count+"/"+ranking.total+" địa bàn đủ bằng chứng thứ cấp. Không dùng phiếu khảo sát."
    ].join(" ");
    table("secondary",["Hạng","Địa bàn","Mã","Điểm"],ranking.results.filter(r=>r.rank!=null).map(r=>[r.rank,r.name,r.geo_code,r.score]));
  }catch(err){note.textContent=err.message;}
}));
$("reload").onclick = run(() => refresh());
$("category").onchange = run(() => refresh({ category: category() }));
$("orders").onsubmit = run(async () => {
  if (!data || category() !== study.category) throw Error("Chờ tải xong nhóm ngành.");
  const lines = $("csv")
    .value.trim()
    .split(/\r?\n/)
    .map((s) => s.trim())
    .filter(Boolean);
  if (/^ma_xa[,;]so_don$/i.test(lines[0])) lines.shift();
  if (!lines.length) throw Error("Cần có ít nhất một dòng dữ liệu.");
  const transactions = lines.map((s) => {
    const m = s.match(/^(\d{5})\s*[,;]\s*(\d+)$/);
    if (!m) throw Error("Dùng mã 5 chữ số, dấu phẩy và tổng số đơn nguyên không âm.");
    return { ward: m[1], orders: Number(m[2]) };
  });
  const wards = new Set(data.wards.map((r) => r.ward));
  if (transactions.some((r) => !wards.has(r.ward)))
    throw Error("Mã xã/phường không thuộc địa giới Hà Nội 2025. Tra mã ở Tổng quan.");
  if (new Set(transactions.map((r) => r.ward)).size !== lines.length)
    throw Error("Mỗi địa bàn chỉ có một tổng đơn trong tháng.");
  await refresh({ category: category(), period: $("period").value, transactions });
  $("ward").value = transactions[0].ward;
  renderSignal();
});
$("resetOrders").onclick = run(async () => {
  await refresh({ category: category() });
  $("period").value = "";
  $("csv").value = "";
});
// ---------- bản đồ WeMap ở tab Mặt bằng: chỉ nạp SDK khi mở tab, để các tab khác không gọi WeMap ----------
const MAP = window.STUDIO_MAP;
const pins = new Map();  // hàng nhập liệu -> điểm trên bản đồ
let siteMap = null, siteReady = false, siteOpening = false, siteTimer, placing = null;
const rows = () => [...$("points").children];
const field = (row, name) => row.querySelector('[name="' + name + '"]');
function rowPoint(row) {
  const lng = field(row, "lng").valueAsNumber, lat = field(row, "lat").valueAsNumber;
  return lng >= 104 && lng <= 107 && lat >= 20 && lat <= 22 ? [lng, lat] : null;
}
function siteNote() {
  $("site-map-note").textContent = !siteReady ? "Đang tải bản đồ…"
    : placing ? "Bấm lên bản đồ để đặt mặt bằng " + (rows().indexOf(placing) + 1) + "."
    : "Kéo số trên bản đồ để chỉnh vị trí. Vòng tròn là bán kính so sánh. "
      + (MAP.mode === "online" ? "© WeMap · © OpenStreetMap contributors" : "Nền nội bộ, không gọi WeMap.");
}
/** Đóng bản đồ và báo lý do. Không hiện lỗi gốc vì địa chỉ trong lỗi có thể chứa khóa. Mở lại tab là thử lại. */
function closeSiteMap(reason) {
  clearTimeout(siteTimer);
  const old = siteMap;
  siteMap = placing = null;
  siteReady = siteOpening = false;
  pins.clear();
  $("site-map").hidden = true;
  syncSites();
  $("site-map-note").textContent = reason + " Vẫn nhập được tọa độ ở dưới.";
  try {
    old?.remove();
  } catch { /* SDK chưa dựng xong */ }
}
function loadSdk() {
  if (window.wemapgl) return Promise.resolve();
  const add = (tag, attrs) => new Promise((resolve, reject) => {
    const node = Object.assign(document.createElement(tag), attrs, { crossOrigin: "anonymous", onload: resolve, onerror: reject });
    document.head.append(node);
  });
  const { css, js } = MAP.sdk;
  return Promise.all([
    add("link", { rel: "stylesheet", href: css.url, integrity: css.integrity }),
    add("script", { src: js.url, integrity: js.integrity }),
  ]);
}
async function openSiteMap() {
  if (MAP.mode === "none" || siteOpening) return;
  if (siteMap) return siteMap.resize();
  siteOpening = true;
  siteNote();
  $("site-map").hidden = false;
  try {
    await loadSdk();
    const gl = window.wemapgl;
    siteMap = new gl.Map({
      ...(MAP.mode === "online"
        ? { accessToken: MAP.token, style: "wemap://" + MAP.style + "/style.json" }
        : { style: { version: 8, sources: {}, layers: [{ id: "paper", type: "background", paint: { "background-color": "#edf2ee" } }] } }),
      container: "site-map",
      center: [105.844, 21.026],
      zoom: 13,
      scrollZoom: false,  // con lăn chuột để cuộn trang; phóng bằng nút hoặc bấm đúp
    });
    siteMap.addControl(new gl.NavigationControl(), "bottom-right");
  } catch {
    return closeSiteMap("Không tải được WeMap SDK.");
  }
  const map = siteMap;
  siteOpening = false;
  siteTimer = setTimeout(() => closeSiteMap("WeMap chưa phản hồi."), 18000);
  map.on("error", (ev) => {
    if (map !== siteMap) return;
    const status = Number(ev?.error?.status);
    if ([401, 403, 429].includes(status)) closeSiteMap("WeMap từ chối truy cập (" + status + ").");
    else if (!siteReady) closeSiteMap("Không kết nối được WeMap.");
  });
  map.on("style.load", () => {
    if (map !== siteMap) return;
    clearTimeout(siteTimer);
    siteReady = true;
    const data = { type: "FeatureCollection", features: [] };
    if (MAP.mode === "offline") {
      map.addSource("wards", { type: "geojson", data });
      map.addLayer({ id: "wards", type: "line", source: "wards", paint: { "line-color": "#8a978f" } });
      fetch("/api/v1/regions").then((r) => r.json()).then((all) => map.getSource("wards")?.setData(
        { ...all, features: all.features.filter((f) => f.properties.level === "xa_phuong") })).catch(() => {});
    }
    map.addSource("rings", { type: "geojson", data });
    map.addLayer({ id: "rings-fill", type: "fill", source: "rings", paint: { "fill-color": "#28594d", "fill-opacity": 0.12 } });
    map.addLayer({ id: "rings-line", type: "line", source: "rings", paint: { "line-color": "#28594d", "line-width": 1.5 } });
    syncSites();
    fitSites();
  });
  map.on("click", (ev) => {
    if (!placing) return;
    const row = placing;
    place(null);
    moveSite(row, ev.lngLat);
  });
}
function place(row) {
  placing = row;
  syncSites();
  if (row) $("site-map").scrollIntoView({ block: "nearest" });
}
function moveSite(row, at) {
  field(row, "lng").value = at.lng.toFixed(6);
  field(row, "lat").value = at.lat.toFixed(6);
  if (!field(row, "name").value.trim()) field(row, "name").value = "Mặt bằng " + (rows().indexOf(row) + 1);
  invalidate();
}
function ring([lng, lat], metres) {
  const dy = metres / 110720, dx = dy / Math.cos((lat * Math.PI) / 180);
  return Array.from({ length: 65 }, (_, i) => [lng + dx * Math.cos((i * Math.PI) / 32), lat + dy * Math.sin((i * Math.PI) / 32)]);
}
const siteRadius = () => Math.min(3000, Math.max(0, $("radius").valueAsNumber || 0));
/** Vẽ lại số thứ tự, điểm và vòng bán kính theo các ô nhập: ô nhập là nơi giữ dữ liệu duy nhất. */
function syncSites() {
  const list = rows();
  if (placing && !list.includes(placing)) placing = null;
  list.forEach((row, i) => {
    row.querySelector("label").firstChild.textContent = "Mặt bằng " + (i + 1);
    const pick = row.querySelector(".place");
    pick.hidden = !siteReady;
    pick.setAttribute("aria-pressed", row === placing);
    const at = rowPoint(row), link = row.querySelector(".on-map");
    link.hidden = !at;
    if (at) link.href = mapLink("", { a: at }).href;
  });
  if (!siteReady) return;
  for (const [row, pin] of pins)
    if (!list.includes(row) || !rowPoint(row)) {
      pin.remove();
      pins.delete(row);
    }
  const features = [];
  list.forEach((row, i) => {
    const at = rowPoint(row);
    if (!at) return;
    let pin = pins.get(row);
    if (pin) pin.setLngLat(at);
    else {
      pin = new window.wemapgl.Marker({ element: el("div", null, "site-pin a"), draggable: true }).setLngLat(at).addTo(siteMap);
      pin.on("dragend", () => moveSite(row, pin.getLngLat()));
      pins.set(row, pin);
    }
    const node = pin.getElement();
    node.textContent = i + 1;
    node.title = field(row, "name").value;
    features.push({ type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [ring(at, siteRadius())] } });
  });
  siteMap.getSource("rings")?.setData({ type: "FeatureCollection", features });
  siteMap.getCanvas().style.cursor = placing ? "crosshair" : "";
  siteNote();
}
function fitSites() {
  const edge = rows().map(rowPoint).filter(Boolean).flatMap((at) => ring(at, siteRadius()));
  if (!siteReady || !edge.length) return;
  const x = edge.map((p) => p[0]), y = edge.map((p) => p[1]);
  siteMap.fitBounds([[Math.min(...x), Math.min(...y)], [Math.max(...x), Math.max(...y)]], { padding: 32, maxZoom: 15, duration: 0 });
}
function invalidate() {
  $("decision").textContent="";
  comparison = null;
  $("siteResult").replaceChildren();
  syncSites();
}
$("points").oninput = invalidate;
$("radius").oninput = invalidate;
function addPoint(site = {}) {
  const box = $("points");
  if (box.childElementCount >= 8) return;
  const line = el("div", null, "point");
  for (const [key, caption] of [
    ["name", "Mặt bằng"],
    ["lng", "Kinh độ"],
    ["lat", "Vĩ độ"],
  ]) {
    const label = el("label", caption),
      input = el("input", null, "input");
    input.required = true;
    input.name = key;
    input.type = key === "name" ? "text" : "number";
    input.step = "any";
    input.maxLength = 64;
    input.value = site[key] ?? "";
    label.append(input);
    line.append(label);
  }
  const pick = button("Đặt trên bản đồ", () => place(placing === line ? null : line), false);
  pick.classList.add("place");
  const actions = el("div", null, "point-actions");
  const onMap = mapLink("Mở ở bản đồ chính", {}, "btn small on-map");
  onMap.title = "Đặt làm cửa hàng A để xem vùng phục vụ, chỉ đường và danh sách xác minh";
  actions.append(
    pick,
    onMap,
    button("Bỏ", () => {
      if (box.childElementCount > 2) {
        line.remove();
        invalidate();
      } else notify("Cần ít nhất hai mặt bằng.", true);
    }),
  );
  line.append(actions);
  box.append(line);
  invalidate();
  return line;
}
if (LINK.sites.length) {
  $("site-example").hidden = true;
  LINK.sites.forEach((s, i) => addPoint({ ...s, name: s.name || "Mặt bằng " + (i + 1) }));
  if (LINK.sites.length < 2) addPoint();  // so sánh cần ít nhất hai nơi: để trống cho người dùng đặt
} else {
  addPoint({ name: "Điểm A", lng: 105.837, lat: 21.025 });
  addPoint({ name: "Điểm B", lng: 105.851, lat: 21.027 });
}
$("addSite").onclick = () => {
  const line = addPoint();
  if (line && siteReady) place(line);  // thêm xong là chấm được ngay
};
function readPlan() {
  const sites = [...$("points").children].map((n) =>
    Object.fromEntries(
      [...n.querySelectorAll("input")].map((i) => [
        i.name,
        i.type === "number" ? i.valueAsNumber : i.value.trim(),
      ]),
    ),
  );
  return { supply:supply(), category: category(), radius: $("radius").valueAsNumber, sites };
}
async function analyze() {
  invalidate();
  const input = readPlan();
  const res = await request("sites", input);
  if (JSON.stringify(input) !== JSON.stringify(readPlan())) return;
  comparison = input;
  table(
    "siteResult",
    ["Mặt bằng", "Bán kính (m)", "Dân số ước tính", "Cùng ngành", "Cùng ngành trên 10.000 dân", "Phủ địa giới (%)","Bản ghi kinh doanh"],
    res.sites.map((r) => [
      r.name,
      res.radius,
      r.population_estimate,
      r.competitors,
      r.per_10k,
      Math.round(r.area_coverage * 100),sumOutlets(r.outlets),
    ]),
  );
  const ranked=res.sites.filter(r=>r.area_coverage>=0.9 && r.per_10k!=null).sort((a,b)=>a.per_10k-b.per_10k);
  $("decision").textContent=sourceName(input.supply)+" · "+(ranked.length>=2 && ranked[0].per_10k<ranked[1].per_10k
    ?"Nếu ưu tiên ít đối thủ trên 10.000 dân, xem xét "+ranked[0].name+" trong nhóm phủ địa giới từ 90%. Chưa tính chi phí thuê và lưu lượng khách."
    :"Chưa đủ khác biệt hoặc độ phủ để chọn phương án.");
  notify("Đã so sánh " + res.sites.length + " điểm. Báo cáo sẽ kèm phương án này.");
}
$("compare").onsubmit = run(analyze);
// ---------- phương án đã lưu: tài khoản khi đã đăng nhập, trình duyệt khi chưa ----------
const signedIn = "signedIn" in document.querySelector(".studio").dataset;
const gridKey = "vietmarket.caugiay.v1";
async function projectCall(path = "", method = "GET", payload) {
  const r = await fetch("/api/v1/projects" + path, {
    method,
    cache: "no-store",
    headers: payload ? { "Content-Type": "application/json" } : {},
    body: payload && JSON.stringify(payload),
  });
  if (r.ok) return r.status === 204 ? null : r.json();
  let detail;
  try {
    detail = (await r.json()).detail;
  } catch {}
  const err = Error(detail?.message || (typeof detail === "string" ? detail : "Không lưu hoặc mở được phương án (" + r.status + ")."));
  err.code = detail?.code;
  throw err;
}
const saveProject = (name, content) => projectCall("", "POST", { name, content });
const accountProjects = async (kind) =>
  signedIn ? (await projectCall()).items.filter((p) => p.content.kind === kind) : [];
const gridContent = (p) => ({
  kind: "grid", cell: p.id, school: Number(p.school) || 0, max_other: p.max === "" ? null : Number(p.max),
});
function localGrid() {
  try {
    const a = JSON.parse(localStorage.getItem(gridKey));
    return Array.isArray(a) ? a.filter((p) => p && typeof p.id === "string") : [];
  } catch {
    return [];
  }
}
let savedPlans = [];
async function plans() {
  const mine = (await accountProjects("sites")).map((p) => ({ id: p.id, name: p.name, plan: p.content.comparison }));
  const local = get("plans", []).map((p) => ({ ...p, id: "" }));
  savedPlans = [...mine, ...local];
  $("plans").replaceChildren(
    new Option("Mở phương án đã lưu", ""),
    ...savedPlans.map((p, i) => new Option(p.name + (signedIn && !p.id ? " (trên máy này)" : ""), i)),
  );
  const waiting = local.length + localGrid().length;
  $("importPlans").hidden = !signedIn || !waiting;
  $("importPlans").textContent = "Chuyển " + waiting + " phương án trên máy vào tài khoản";
}
run(plans)();
$("savePlan").onclick = run(async () => {
  if (!$("compare").reportValidity()) return;
  const name = $("planName").value.trim();
  if (!name) throw Error("Đặt tên phương án trước khi lưu.");
  if (savedPlans.some((x) => x.name === name)) throw Error("Tên đã dùng. Chọn tên khác hoặc xóa bản cũ.");
  await analyze();
  if (!comparison) return;
  if (signedIn) await saveProject(name, { kind: "sites", comparison });
  else put("plans", [...get("plans", []), { name, plan: comparison }]);
  await plans();
  $("plans").value = savedPlans.findIndex((p) => p.name === name);
  notify(signedIn ? "Đã lưu phương án vào tài khoản." : "Đã lưu phương án trên trình duyệt này.");
});
async function openPlan(name, p) {
  $("planName").value = name;
  if (category() !== p.category || supply()!==(p.supply||"osm")) {
    $("market-source").value=p.supply||"osm";
    $("category").value = p.category;
    await refresh({ category: p.category });
  }
  $("radius").value = p.radius;
  $("points").replaceChildren();
  p.sites.forEach((s) => addPoint(s));
  fitSites();
  await analyze();
}
const pickedPlan = () => ($("plans").value === "" ? null : savedPlans[$("plans").value]);
$("plans").onchange = run(async () => {
  const entry = pickedPlan();
  if (entry) await openPlan(entry.name, entry.plan);
});
$("deletePlan").onclick = run(async () => {
  const entry = pickedPlan();
  if (!entry || !confirm("Xóa bản lưu " + entry.name + "?")) return;
  if (entry.id) await projectCall("/" + entry.id, "DELETE");
  else put("plans", get("plans", []).filter((p) => p.name !== entry.name));
  await plans();
  notify("Đã xóa bản lưu.");
});
/** Chuyển từng phương án; xong cái nào mới bỏ cái đó khỏi trình duyệt nên dừng giữa chừng không mất gì. */
$("importPlans").onclick = run(async () => {
  $("importPlans").disabled = true;
  let moved = 0, problem = "";
  const queue = [
    ...get("plans", []).map((p) => ({ name: p.name, content: { kind: "sites", comparison: p.plan },
      forget: () => put("plans", get("plans", []).filter((x) => x.name !== p.name)) })),
    ...localGrid().map((p) => ({ name: "Ô " + p.id + ", Cầu Giấy", content: gridContent(p),
      forget: () => localStorage.setItem(gridKey,
        JSON.stringify(localGrid().filter((x) => JSON.stringify(x) !== JSON.stringify(p)))) })),
  ];
  try {
    for (const item of queue) {
      try {
        await saveProject(item.name, item.content);
      } catch (err) {
        problem = err.message;
        if (err.code) break;  // hết chỗ hoặc hết phiên: các phương án sau cũng sẽ bị từ chối
        continue;
      }
      item.forget();
      moved++;
    }
    await plans();
    document.dispatchEvent(new Event("projects-changed"));
  } finally {
    $("importPlans").disabled = false;
  }
  notify("Đã chuyển " + moved + "/" + queue.length + " phương án." +
    (problem ? " Phần còn lại vẫn ở trên máy. " + problem : ""), Boolean(problem));
});
/** Mở dự án từ trang Dự án của tôi: /studio?project=<mã>. */
async function openLinked() {
  const id = document.querySelector(".studio").dataset.project;
  if (!id) return;
  const p = await projectCall("/" + id);
  if (p.content.kind === "sites") {
    tab("sites");
    await openPlan(p.name, p.content.comparison);
  } else if (p.content.kind === "grid") {
    document.dispatchEvent(new CustomEvent("open-grid", { detail: p.content }));
  } else location.replace("/?project=" + id);
}
const role = {
  outlet: "Điểm kinh doanh",
  registered_address: "Địa chỉ đăng ký",
  branch: "Chi nhánh",
  representative: "Văn phòng đại diện",
  headquarters: "Trụ sở chính",
};
const basis = {
  directory: "Danh bạ",
  public_detail: "Hồ sơ công khai",
  registration: "Cùng mã số",
  name_keyword: "Gợi ý từ tên",
  conflict: "Mâu thuẫn mã",
  keyword_conflict: "Tên đa nghĩa",
  unknown: "Chưa rõ",
};
<<<<<<< HEAD
function firmPlace(r) {
  const cell = el("span", [r.guide_tier || r.tier, r.location_note,
    r.road_gap_m == null ? "" : "Cách đoạn đường OSM " + fmt(r.road_gap_m) + " m",
    r.longitude == null ? "" : r.latitude.toFixed(6) + ", " + r.longitude.toFixed(6),
  ].filter(Boolean).join(" · "));
  if (r.longitude != null)
    cell.append(el("br"), mapLink("Xem trên bản đồ", { firm: r.site_id, at: [r.longitude, r.latitude] }));
  return cell;
=======
function directoryLink(r){
  if(!r.mapped_id)return r.site_id;
  const link=el("a",r.site_id);
  link.href="/?"+new URLSearchParams({companies:"off",layer:"coverage",market_id:r.site_id});
  return link;
>>>>>>> origin/main
}
let lookupVersion = 0;
async function loadCompanies() {
  const version = ++lookupVersion;
  notify("Đang đối chiếu danh bạ…");
  const params = new URLSearchParams({
    q: $("firm").value.trim(),
    budget: $("budget").value,
    limit: 20,
    offset: companyPage * 20,
  });
  if ($("industry").value) params.set("industry",$("industry").value);
  if ($("industry-basis").value) params.set("basis", $("industry-basis").value);
  if ($("accuracy").value) params.set("accuracy", $("accuracy").value);
  const d = await request("verification?" + params);
  if (version !== lookupVersion) return;
  companiesLoaded = true;
  if($("industry").options.length===1) for(const [name,count] of d.industries||[]) $("industry").add(new Option(name+" ("+fmt(count)+")",name));
  const q = d.queue;
  $("quota").textContent =
    fmt(q.pending) +
    " hồ sơ có địa chỉ chờ đối chiếu · " +
    fmt(q.total) +
    " nhóm · " +
    fmt(q.lane_hints) +
    " gợi ý ngách cần kiểm tra · " +
    q.proposed.length +
    " lượt dự kiến cho " +
    q.impact +
    " hồ sơ · Đã gọi 0 lượt";
  table(
    "queue",
    ["Ưu tiên", "Địa chỉ", "Hồ sơ", "Căn cứ", "Mã mẫu"],
    (q.budget ? q.proposed : q.top).map((r, i) => [
      i + 1,
      r.address,
      r.records,
      r.local_match
        ? "Đã có điểm cùng địa chỉ"
        : r.review_hint
          ? "Gợi ý " + r.review_hint
          : r.urban_lane
            ? "Ngõ nội thành"
            : "Cần đối chiếu",
      button(r.example, () => {
        $("firm").value = r.example;
        $("industry-basis").value = "";
        $("industry").value="";
        $("accuracy").value = "";
        companyPage = 0;
        run(loadCompanies)();
      }),
    ]),
  );
  $("industry-summary").textContent = fmt(d.mapped)+" hồ sơ có mốc · "+fmt(d.positions)+" vị trí · "+fmt(d.location_counts.missing||0)+" thiếu vị trí. Toàn danh bạ · " + Object.entries(d.industry_sources)
    .map(([key, value]) => (basis[key] || key) + " " + fmt(value)).join(" · ");
  $("industry-summary").textContent += " · " + fmt(d.location_counts.check || 0) + " hồ sơ cần đối chiếu vị trí.";
  $("coverage").textContent =
    fmt(d.matched) +
    " kết quả trên " +
    fmt(d.records) +
    " hồ sơ không bị loại hoặc che trùng · " +
    fmt(d.industry_sources.public_detail || 0) +
    " ngành bổ sung · Trang " +
    (companyPage + 1);
  table(
    "firms",
    ["Hồ sơ", "Tên", "Địa chỉ", "Ngành", "Căn cứ", "Loại địa điểm", "Vị trí và đối chiếu"],
    d.companies.map((r) => [
      directoryLink(r),
      r.name + (r.possible_duplicate ? " · Có thể trùng" : ""),
      r.review_hint ? r.address + " · Gợi ý cần duyệt " + r.review_hint : r.address,
      r.industry,
      basis[r.basis] + (r.evidence ? " · " + (Array.isArray(r.evidence) ? r.evidence.join(", ") : r.evidence) : ""),
      role[r.role],
<<<<<<< HEAD
      firmPlace(r),
=======
      [r.guide_tier || r.tier, r.location_note,r.shift_m!=null?"Dịch chuyển "+fmt(r.shift_m)+" m, chưa duyệt":"",
        r.road_gap_m == null ? "" : "Cách đoạn đường OSM " + fmt(r.road_gap_m) + " m",
        r.longitude == null ? "" : r.latitude.toFixed(6) + ", " + r.longitude.toFixed(6)
      ].filter(Boolean).join(" · "),
>>>>>>> origin/main
    ]),
  );
  $("prev").disabled = companyPage === 0;
  $("next").disabled = (companyPage + 1) * 20 >= d.matched;
  notify("Đã đối chiếu danh bạ ngoại tuyến. Bộ lọc tên áp dụng cho bảng tra cứu.");
}
$("industry").onchange = $("accuracy").onchange = $("industry-basis").onchange = $("lookup").onsubmit = $("batch").onsubmit = run(() => {
  companyPage = 0;
  return loadCompanies();
});
function flip(delta) {
  return run(async () => {
    const page = companyPage;
    companyPage = Math.max(0, page + delta);
    $("prev").disabled = $("next").disabled = true;
    try {
      await loadCompanies();
    } catch (error) {
      companyPage = page;
      $("prev").disabled = !page;
      $("next").disabled = false;
      throw error;
    }
  });
}
$("prev").onclick = flip(-1);
$("next").onclick = flip(1);
function snapshot(r) {
  return {
    ward: r.ward,
    name: r.name,
    pop: r.population,
    revision: r.revision,
    ids: r.competitor_ids,
    supply:study.supply,
    category: study.category,
  };
}
function checkAlerts() {
  const list = get("watch", []),
    history = get("events", []);
  const next = list.map((prev) => {
    if (prev.category !== study.category || (prev.supply||"osm")!==study.supply) return prev;
    const r = data.wards.find((w) => w.ward === prev.ward);
    if (!r) return prev;
    const now = snapshot(r),
      old = new Set(prev.ids),
      added = now.ids.filter((id) => !old.has(id));
    if (added.length || prev.revision !== now.revision || prev.pop !== now.pop || prev.name !== now.name) {
      const msg = added.length
        ? "Ghi nhận " + added.length + " điểm cùng ngành mới (" + added.slice(0, 3).join(", ") + ")"
        : "Dữ liệu điểm hoặc địa bàn đã thay đổi";
      history.unshift({
        text:
          new Date().toLocaleString("vi-VN") +
          " · " +
          now.name +
          " · " +
          $("category").selectedOptions[0].text +
          " · " +
          msg,
        unread: true,
      });
    }
    return now;
  });
  if (list.length) {
    put("events", history.slice(0, 100));
    put("watch", next);
  }
}
function showAlerts() {
  const saved = get("watch", []),
    events = get("events", []);
  $("watch").replaceChildren(
    ...saved.map((entry, i) => {
      const label = [...$("category").options].find((o) => o.value === entry.category)?.text;
<<<<<<< HEAD
      const p = el("p"), name = el("span");
      name.append(mapLink(entry.name, { ward: entry.ward }), ", ngành " + label.toLowerCase());
      p.append(name);
=======
      const p = el("p", entry.name + ", ngành " + label.toLowerCase()+" · "+sourceName(entry.supply));
>>>>>>> origin/main
      p.append(
        button("Bỏ theo dõi", () => {
          put(
            "watch",
            get("watch", []).filter((_, j) => j !== i),
          );
          showAlerts();
        }),
      );
      return p;
    }),
  );
  $("badge").textContent = events.filter((e) => e.unread).length || "";
  $("events").replaceChildren(
    ...(events.length
      ? events.map((e) => el(e.unread ? "h4" : "p", e.text))
      : [el("p", "Chưa ghi nhận thay đổi.", "empty")]),
  );
}
$("subscribe").onclick = run(() => {
  if (!chosen.size || !data) throw Error("Hãy chọn địa bàn ở Tổng quan trước.");
  const saved = get("watch", []);
  for (const row of data.wards)
    if (chosen.has(row.ward) && !saved.some((x) => x.category === study.category && (x.supply||"osm")===study.supply && x.ward === row.ward))
      saved.push(snapshot(row));
  put("watch", saved);
  showAlerts();
  notify("Đã lưu mốc so sánh trên máy.");
});
$("ack").onclick = () => {
  put(
    "events",
    get("events", []).map((e) => ({ ...e, unread: false })),
  );
  showAlerts();
};
setInterval(() => {
  if (
    !document.hidden &&
    get("watch", []).some((e) => e.category === category()) &&
    category() === study.category
  )
    run(() => refresh())();
}, 300000);
async function download(format) {
  if (!data || category() !== study.category || study.supply!==supply()) throw Error("Vui lòng đợi tải xong dữ liệu.");
  const price = category() === "cafe" && $("price").value ? $("price").valueAsNumber : null;
  if (price !== null && (!Number.isInteger(price) || price < 1 || price > 1e8))
    throw Error("Giá không hợp lệ.");
  const blob = await request("report", {
    study: { ...study, price },
    wards: [...chosen],
    comparison,
    format,
  });
  const a = el("a");
  a.href = URL.createObjectURL(blob);
  a.download = "VietMarket-Ha-Noi." + format;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 60000);
  notify("Đã tạo báo cáo " + format.toUpperCase() + ".");
}
$("exportPdf").onclick = run(() => download("pdf"));
$("exportXlsx").onclick = run(() => download("xlsx"));
// Các tệp nạp sau gắn việc tải dữ liệu vào nút tab, nên chờ chúng xong rồi mới bấm
document.addEventListener("DOMContentLoaded", () => {
  const button = tabOf(LINK.target);
  if (button && button.getAttribute("aria-pressed") !== "true") button.click();
});
run(async () => {
  try {
    const url=new URLSearchParams(location.search);
    if(["merged","strict"].includes(url.get("supply"))) $("market-source").value=url.get("supply");
    if(url.has("firm"))$("firm").value=url.get("firm").slice(0,100);
    await refresh();
<<<<<<< HEAD
    const linked = LINK.wards.find((code) => chosen.has(code));
    if (linked) {
      $("ward").value = linked;
      renderSignal();
    }
=======
    const view=location.hash.slice(1);
    if(["review","demand","sites","alerts"].includes(view))document.querySelector('[data-tab="'+view+'"]').click();
>>>>>>> origin/main
  } finally {
    await openLinked();  // tổng quan lỗi thì vẫn mở được phương án đã lưu
  }
})();
