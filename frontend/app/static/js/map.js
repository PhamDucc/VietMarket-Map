/*
 * VietMarket Map: bản đồ của trang chính.
 * Chỉ điều khiển bản đồ WeMap GL JS và lấy dữ liệu từ JSON API (/api/v1).
 * Mọi nghiệp vụ (tính điểm, đếm, hồ sơ) nằm ở backend; các bảng bên cạnh do HTMX nạp từ /ui/*.
 */
(function () {
  "use strict";

  const CFG = window.APP_CONFIG || {};
  document.getElementById("map-engine")?.addEventListener("change", event => {
    const url = new URL(location.href);
    url.searchParams.set("map", event.target.value);
    url.searchParams.delete("reason");
    location.assign(url.href);
  });
  const API = CFG.apiBase || "/api/v1";
  const CATS = CFG.cats || [];
  const INDICATORS = CFG.indicators || [];
  const EMPTY = { type: "FeatureCollection", features: [] };
  const RAMP = ["#DCE9E1", "#B3CEC0", "#82AC9A", "#4F8471", "#1E4B40"];
  const NO_DATA = "#D5D6D2";
  const ZONE_COLORS = { 5: "#1f4f86", 10: "#5b8dc4", 15: "#98b7dc" };
  const ROUTE_COLOR = "#b5482f";
  const GRID_BREAKS = [50, 60, 70, 80];  // ngưỡng cố định: lọc ô không làm đổi màu các ô còn lại

  const $ = (sel) => document.querySelector(sel);
  const $$ = (sel) => Array.from(document.querySelectorAll(sel));

  // ---------- trạng thái ----------
  const state = {
    map: null,
    ready: false,
    areas: null,          // GeoJSON gốc từ API
    pois: null,
    indicator: CFG.defaultIndicator || "cafe_density",
    opacity: Number(($("#opacity") || {}).value || 0.75),
    visibleCats: $$('input[name="cat"]:checked').map((el) => el.value),
    selected: null,
    breaks: [],
    base: null,           // giá trị nhỏ nhất khi nó được tách thành lớp màu riêng (thường là 0)
    missing: 0,
    drawing: false,
    draft: [],
    closed: false,
    fitted: false,        // chỉ tự canh khung bản đồ theo dữ liệu một lần
    picking: null,        // "a" | "b" khi đang chờ người dùng chấm điểm
    points: { a: null, b: null },  // A: cửa hàng, B: điểm đi; [kinh độ, vĩ độ]
    markers: { a: null, b: null, sites: [] },
    rings: EMPTY,         // vòng 400 m, 800 m đường thẳng quanh điểm A
    zones: EMPTY,
    route: EMPTY,
    geocoder: null,       // điều khiển WeGeocoder của WeMap SDK
    grid: null,           // lưới 250 m đang bật: { cells, total, picked }
    gridRun: 0,           // bỏ kết quả lưới về muộn sau khi đã đổi bộ lọc
    checks: {},           // kết quả bước Xác minh của điểm A: { mã mục: "ok" | "issue" }
    routeRun: 0,          // bỏ kết quả chỉ đường về muộn sau khi điểm đã đổi
  };

  // ---------- tiện ích ----------
  const nf0 = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 });
  const nf1 = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 1 });
  const fmt = (v, digits) =>
    v === null || v === undefined || Number.isNaN(v) ? "chưa có" : (digits ? nf1 : nf0).format(v);

  async function getJSON(path) {
    const r = await fetch(API + path);
    if (!r.ok) throw new Error(r.status + " " + (await r.text()));
    return r.json();
  }

  /** Ngưỡng chia lớp theo phân vị; đã loại trùng, tăng dần.
      Nhiều địa bàn cùng giá trị nhỏ nhất (ví dụ 0 quán) thì chúng thành một lớp riêng,
      phần còn lại chia phân vị, để bản đồ không dồn về hai ba màu. */
  function quantileBreaks(values, classes) {
    classes = classes || 5;
    let v = values.filter(Number.isFinite).sort((a, b) => a - b);
    state.base = null;
    if (v.length < 2) return [];
    const out = [];
    const rest = v.filter((x) => x > v[0]);
    if (rest.length > 1 && v.length - rest.length > v.length / classes) {
      state.base = v[0];
      out.push(rest[0]);
      v = rest;
      classes--;
    }
    for (let i = 1; i < classes; i++) {
      const q = v[Math.min(v.length - 1, Math.floor((i * v.length) / classes))];
      if (out.length === 0 || q > out[out.length - 1]) out.push(q);
    }
    return state.base === null ? out.filter((t) => t > v[0]) : out;
  }

  function classColors(nBreaks) {
    const n = nBreaks + 1;
    if (n === 1) return [RAMP[2]];
    return Array.from({ length: n }, (_, i) => RAMP[Math.round((i * (RAMP.length - 1)) / (n - 1))]);
  }

  /** Biểu thức tô màu: step theo ngưỡng phân vị; địa bàn thiếu dữ liệu tô màu xám. */
  function fillExpression(breaks) {
    const colors = classColors(breaks.length);
    const step = ["step", ["get", "v"], colors[0]];
    breaks.forEach((b, i) => step.push(b, colors[i + 1]));
    const input = breaks.length ? step : colors[0];
    return ["case", ["==", ["typeof", ["get", "v"]], "number"], input, NO_DATA];
  }

  function bboxOf(fc) {
    let minX = 180, minY = 90, maxX = -180, maxY = -90, any = false;
    const walk = (c) => {
      if (Array.isArray(c) && typeof c[0] === "number") {
        minX = Math.min(minX, c[0]); maxX = Math.max(maxX, c[0]);
        minY = Math.min(minY, c[1]); maxY = Math.max(maxY, c[1]);
        any = true;
      } else if (Array.isArray(c)) c.forEach(walk);
    };
    fc.features.forEach((f) => walk(f.geometry && f.geometry.coordinates));
    return any ? [minX, minY, maxX, maxY] : null;
  }

  const indicatorDef = () => INDICATORS.find((i) => i.id === state.indicator) || INDICATORS[0];

  /** Gán giá trị chỉ số đang chọn vào thuộc tính "v" của từng địa bàn và tính ngưỡng màu. */
  function areasWithValue() {
    if (!state.areas) return EMPTY;
    const feats = state.areas.features.map((f) => {
      const v = f.properties[state.indicator];
      return { ...f, properties: { ...f.properties, v: typeof v === "number" ? v : null } };
    });
    const vals = feats.map((f) => f.properties.v).filter((v) => typeof v === "number");
    state.breaks = quantileBreaks(vals);
    state.missing = feats.length - vals.length;
    return { type: "FeatureCollection", features: feats };
  }

  // ---------- chú giải ----------
  function renderLegend() {
    const el = $("#legend");
    if (!el) return;
    if (!state.grid && (!state.areas || state.areas.features.length === 0)) { el.hidden = true; return; }
    const ind = state.grid ? { label: "Điểm ô 250 m, Cầu Giấy", unit: "thang 0–100", digits: 0,
      note: "Sàng lọc sơ bộ: 60% điểm hút khách trong 400 m, 40% ít quán trong ô." } : indicatorDef();
    const b = state.grid ? GRID_BREAKS : state.breaks;
    const base = state.grid ? null : state.base;
    const colors = classColors(b.length);
    // Tăng số chữ số thập phân tới khi các ngưỡng không còn in ra trùng nhau (0,02 không thành "0")
    let digits = Number(ind.digits || 0), marks;
    // Dân số cấp tỉnh: số bảy chữ số không đủ chỗ dưới thang màu, đổi sang triệu
    const million = Math.max(...b) >= 1e6;
    const ticks = (base === null ? b : [base, ...b]).map((t) => million ? t / 1e6 : t);
    if (million) digits = 1;
    do {
      const nf = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: digits });
      marks = ticks.map((t) => nf.format(t));
    } while (new Set(marks).size < marks.length && digits++ < 3);
    if (base === null) marks.unshift("0");
    el.replaceChildren();
    const title = document.createElement("strong");
    title.textContent = ind.label + " ";
    const unit = document.createElement("small");
    unit.textContent = "(" + (million ? "triệu " : "") + ind.unit + ")";
    // Thang màu liền nhau, số ghi ngay tại ranh giới giữa hai lớp
    const scale = document.createElement("div");
    scale.className = "legend-scale";
    colors.forEach((c, i) => {
      const cell = document.createElement("span");
      cell.style.background = c;
      const hi = marks[i + 1];
      cell.title = i === 0 ? (hi ? "Dưới " + hi : "Mọi giá trị")
        : hi ? marks[i] + " đến dưới " + hi : "Từ " + marks[i] + " trở lên";
      const mark = document.createElement("b");
      mark.textContent = marks[i];
      cell.append(mark);
      scale.append(cell);
    });
    const rows = document.createElement("div");
    rows.className = "legend-rows";
    const row = (color, text, cls) => {
      const d = document.createElement("div");
      const i = document.createElement("i");
      i.className = cls || "";
      i.style.background = color;
      d.append(i, text);
      rows.append(d);
    };
    if (state.grid) {
      const missing = state.grid.cells.filter((c) => c.score === null).length;
      if (missing) row(NO_DATA, "Không đủ dữ liệu để chấm (" + fmt(missing) + " ô)", "nodata");
      if (state.grid.cells.some(isWeak)) row("", "Ô ít tín hiệu, kém tin cậy", "weak");
    } else if (state.missing > 0) row(NO_DATA, "Chưa có dữ liệu (" + fmt(state.missing) + " địa bàn)", "nodata");
    if (state.zones.features.length)
      Object.entries(ZONE_COLORS).forEach(([m, c]) => row(c, "Vùng phục vụ " + m + " phút", "zone"));
    if (state.rings.features.length) row("", "Vòng 400 m, 800 m quanh A", "ring");
    if (state.route.features.length) row(ROUTE_COLOR, "Tuyến từ B tới A", "line");
    if (state.points.a && state.points.b) row("", "Đường thẳng A–B", "dash");
    // Bản đồ nội bộ vẽ điểm không có chữ nên cần chú giải; bản WeMap ghi A, B, số ngay trên điểm
    if (state.local) {
      if (state.points.a) row("#b5482f", "Cửa hàng A", "dot");
      if (state.points.b) row("#202b28", "Điểm đi B", "dot");
      if (state.markers.sites.length) row("#5b6962", "Địa điểm gợi ý", "dot");
    }
    const note = document.createElement("p");
    note.textContent = ind.note;
    const src = document.createElement("p");
    if (!state.grid) {
      const years = [...new Set(state.areas.features.map((f) => f.properties.pop_period).filter(Boolean))].sort();
      const when = state.indicator === "population" ? years.length && "Số liệu năm " + years.join(", ")
        : CFG.poiPeriod && "Dữ liệu điểm chụp ngày " + CFG.poiPeriod;
      if (when) note.textContent += " " + when + ".";
    }
    src.textContent = (CFG.wemapToken ? "© WeMap · " : "") + "© OpenStreetMap contributors";
    // Cả cấp này chưa có số liệu: thang màu bắt đầu bằng 0 sẽ bị đọc thành "0 quán"
    const empty = !state.grid && state.missing === state.areas.features.length;
    el.append(title, unit, ...(empty ? [] : [scale]), rows, note, src);
    el.hidden = false;
  }

  function showMapError(msg) {
    const el = $("#map-error");
    if (!el) return;
    el.textContent = msg;
    el.hidden = false;
  }

  // ---------- nguồn + lớp: gọi lại sau mỗi lần đổi style, vì style mới không chứa lớp của ứng dụng ----------
  /** Lớp chữ đầu tiên của nền: tô màu nằm dưới nó thì tên đường, tên phường vẫn đọc được. */
  function firstLabel(map) {
    try {
      return map.getStyle().layers.find((l) => l.type === "symbol" && l.layout?.["text-field"])?.id;
    } catch {
      return undefined;
    }
  }

  function ensureLayers(map) {
    const under = firstLabel(map);
    if (!map.getSource("areas")) {
      map.addSource("areas", { type: "geojson", data: EMPTY });
      map.addLayer({ id: "areas-fill", type: "fill", source: "areas",
        paint: { "fill-color": NO_DATA, "fill-opacity": 0.7 } }, under);
      map.addLayer({ id: "areas-line", type: "line", source: "areas",
        paint: { "line-color": "#5B6962", "line-opacity": 0.7,
          "line-width": ["interpolate", ["linear"], ["zoom"], 9, 0.5, 13, 1.4] } }, under);
      const none = ["==", ["get", "geo_code"], ""];
      map.addLayer({ id: "areas-selected-casing", type: "line", source: "areas", filter: none,
        layout: { "line-join": "round" }, paint: { "line-color": "#FFFFFF", "line-width": 6 } });
      map.addLayer({ id: "areas-selected", type: "line", source: "areas", filter: none,
        layout: { "line-join": "round" }, paint: { "line-color": "#202B28", "line-width": 2.5 } });
    }
    if (!map.getSource("grid")) {
      map.addSource("grid", { type: "geojson", data: EMPTY });
      map.addLayer({ id: "grid-fill", type: "fill", source: "grid",
        paint: { "fill-color": gridExpression(), "fill-opacity": 0.7 } }, under);
      map.addLayer({ id: "grid-line", type: "line", source: "grid", filter: ["!", ["get", "weak"]],
        paint: { "line-color": "#5B6962", "line-width": 0.8 } }, under);
      map.addLayer({ id: "grid-weak", type: "line", source: "grid", filter: ["get", "weak"],
        paint: { "line-color": "#5B6962", "line-width": 1.2, "line-dasharray": [3, 2] } }, under);
      map.addLayer({ id: "grid-selected", type: "line", source: "grid", filter: ["==", ["get", "id"], ""],
        layout: { "line-join": "round" }, paint: { "line-color": "#202B28", "line-width": 3 } });
    }
    if (!map.getSource("pois")) {
      map.addSource("pois", { type: "geojson", data: EMPTY, ...window.mapClusters.source });
      map.addLayer({ id: "pois-circle", type: "circle", source: "pois", filter: ["!", ["has", "point_count"]],
        paint: {
          "circle-radius": ["interpolate", ["linear"], ["zoom"], 9, 1.2, 12, 2.6, 15, 6],
          "circle-color": ["match", ["get", "category"], ...CATS.flatMap((c) => [c.id, c.color]), "#64748B"],
          "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 10, 0, 13, 1], "circle-stroke-color": "#FFFFFF",
        } });
      window.mapClusters.add(map, "pois", "pois", { "circle-color": poiColour(),
        "circle-stroke-color": "#FFFFFF", "circle-stroke-width": 1.5 }, "#FFFFFF");
    }
    if (!map.getSource("draw")) {
      map.addSource("draw", { type: "geojson", data: EMPTY });
      map.addLayer({ id: "draw-fill", type: "fill", source: "draw", filter: ["==", ["geometry-type"], "Polygon"],
        paint: { "fill-color": "#2F6DA3", "fill-opacity": 0.18 } });
      map.addLayer({ id: "draw-line", type: "line", source: "draw",
        paint: { "line-color": "#2F6DA3", "line-width": 2.5, "line-dasharray": [2, 1] } });
      map.addLayer({ id: "draw-pts", type: "circle", source: "draw", filter: ["==", ["geometry-type"], "Point"],
        paint: { "circle-radius": 4, "circle-color": "#FFFFFF", "circle-stroke-color": "#2F6DA3",
                 "circle-stroke-width": 2 } });
    }
  }

  function ensureSiteLayers(map) {
    if (map.getSource("site-zones")) return;
    map.addSource("site-zones", { type: "geojson", data: state.zones });
    map.addSource("site-rings", { type: "geojson", data: state.rings });
    map.addSource("site-route", { type: "geojson", data: state.route });
    map.addSource("site-straight", { type: "geojson", data: straightLine() });
    const color = ["match", ["get", "minutes"], ...Object.entries(ZONE_COLORS).flatMap(([m, c]) => [Number(m), c]),
      "#64748B"];
    const under = firstLabel(map) || "pois-circle";
    map.addLayer({ id: "site-zones-fill", type: "fill", source: "site-zones",
      paint: { "fill-color": color, "fill-opacity": 0.45 } }, under);
    map.addLayer({ id: "site-zones-line", type: "line", source: "site-zones",
      paint: { "line-color": color, "line-width": 2 } }, under);
    map.addLayer({ id: "site-rings", type: "line", source: "site-rings",
      paint: { "line-color": ROUTE_COLOR, "line-width": 1.5, "line-opacity": 0.8 } }, under);
    map.addLayer({ id: "site-straight", type: "line", source: "site-straight",
      paint: { "line-color": "#202B28", "line-width": 2, "line-dasharray": [2, 2] } });
    map.addLayer({ id: "site-route-casing", type: "line", source: "site-route",
      layout: { "line-cap": "round", "line-join": "round" },
      paint: { "line-color": "#FFFFFF", "line-width": 9 } });
    map.addLayer({ id: "site-route", type: "line", source: "site-route",
      layout: { "line-cap": "round", "line-join": "round" },
      paint: { "line-color": ROUTE_COLOR, "line-width": 4.5 } });
  }

  function updateAreas() {
    const fc = areasWithValue();
    renderLegend();
    if (state.local) state.local.areas(fc, state.breaks, classColors(state.breaks.length), NO_DATA, state.opacity);
    const map = state.map;
    if (!state.ready) return;
    const src = map.getSource("areas");
    if (src) src.setData(fc);
    updatePaint();
  }

  const siteOpacity = () => state.zones.features.length ? Math.min(state.opacity, 0.25) : state.opacity;

  function updatePaint() {
    // Đang xem vùng phục vụ thì làm nhạt lớp chỉ số để hai thang màu không lẫn vào nhau
    // và ẩn hẳn khi bật lưới, vì hai lớp dùng chung một dải màu
    const opacity = state.grid ? 0 : siteOpacity();
    if (state.local) state.local.highlight(state.selected, opacity);
    const map = state.map;
    if (!state.ready || !map.getLayer("areas-fill")) return;
    map.setPaintProperty("areas-fill", "fill-color", fillExpression(state.breaks));
    // Phóng gần thì nhạt dần để đọc được đường và nhà trên nền WeMap
    map.setPaintProperty("areas-fill", "fill-opacity",
      ["interpolate", ["linear"], ["zoom"], 11, opacity, 14, opacity * 0.4]);
    for (const id of ["areas-selected-casing", "areas-selected"])
      map.setFilter(id, ["==", ["get", "geo_code"], state.selected || ""]);
  }

  // ---------- lưới 250 m phường Cầu Giấy: điểm và bộ lọc tính ở backend, ở đây chỉ vẽ ----------
  const isWeak = (c) => c.confidence !== "Tham khảo";
  const cellLabel = (c) => c.score === null ? "chưa chấm điểm · " + c.confidence
    : "Điểm " + fmt(c.score, 1) + " · " + c.confidence;

  const pointParts = (c) => c.parts.map((p) => p.label + " " + fmt(p.points, 1) + "/" + p.max).join(", ");

  function gridColour(score) {
    return typeof score === "number"
      ? classColors(GRID_BREAKS.length)[GRID_BREAKS.filter((t) => score >= t).length] : NO_DATA;
  }

  function gridExpression() {
    const [first, ...rest] = classColors(GRID_BREAKS.length);
    return ["case", ["==", ["typeof", ["get", "score"]], "number"],
      ["step", ["get", "score"], first, ...GRID_BREAKS.flatMap((t, i) => [t, rest[i]])], NO_DATA];
  }

  function updateGrid(zoomTo) {
    const fc = { type: "FeatureCollection", features: (state.grid?.cells || []).map((c) => ({
      type: "Feature", geometry: c.geometry,
      properties: { id: c.id, score: c.score, weak: isWeak(c), label: "Ô " + c.id + ": " + cellLabel(c) } })) };
    const picked = state.grid?.picked || "";
    state.local?.grid(fc, gridColour, siteOpacity(), picked, zoomTo);
    if (!state.ready) return;
    state.map.getSource("grid")?.setData(fc);
    const opacity = siteOpacity();
    state.map.setPaintProperty("grid-fill", "fill-opacity",
      ["interpolate", ["linear"], ["zoom"], 14, opacity, 17, opacity * 0.4]);
    state.map.setFilter("grid-selected", ["==", ["get", "id"], picked]);
    const b = zoomTo && bboxOf(fc);
    if (b) state.map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 40 });
  }

  function cellCard(c) {
    const box = document.createElement("div");
    box.className = "cell-card";
    const add = (tag, text) => {
      const el = document.createElement(tag);
      el.textContent = text;
      box.append(el);
      return el;
    };
    add("strong", "Ô " + c.id);
    add("p", cellLabel(c));
    if (c.parts?.length) add("p", "Gồm: " + pointParts(c) + ".").className = "cell-parts";
    add("p", fmt(c.near) + " điểm hút khách trong 400 m, " + fmt(c.other) + " quán cà phê trong ô (không tính "
      + "chuỗi tách riêng để kiểm chứng). Trường gần nhất: " + (c.school === null ? "chưa có dữ liệu" : fmt(c.school) + " m") + ".")
      .className = "cell-detail";
    // Ô thành cửa hàng A, bỏ chế độ chọn điểm đang dở và chuyển sang tab Vị trí
    const place = () => {
      setPicking(null);
      $("#tab-site").checked = true;
      setPoint("a", [c.x, c.y]);
      closeCell();
    };
    if (c.nearest.length) {
      add("p", "Bấm một điểm để xem đường từ đó tới ô:");
      const list = add("ul", "");
      for (const a of c.nearest) {
        const li = document.createElement("li");
        const kind = CATS.find((k) => k.id === a.category)?.label || a.category;
        const go = document.createElement("button");
        go.type = "button";
        go.className = "link";
        go.textContent = (a.name === a.category ? kind + " chưa có tên" : a.name) + ", " + fmt(a.distance) + " m";
        go.addEventListener("click", () => {
          place();
          setPoint("b", [a.x, a.y]);
          const form = $("#site-route-form");
          form.requestSubmit();
          form.closest(".step").scrollIntoView({ block: "start" });
        });
        li.append(go);
        list.append(li);
      }
    }
    const use = add("button", "Đặt cửa hàng (A) ở ô này");
    use.type = "button";
    use.className = "btn small";
    use.addEventListener("click", place);
    const link = add("a", "Xem ô trong Phân tích");
    link.href = "/studio#demand&" + new URLSearchParams({ cell: c.id });
    return box;
  }

  function unpickCell() {
    if (!state.grid?.picked) return;
    state.grid.picked = "";
    updateGrid();
  }

  /** Đóng thẻ và bỏ viền ô đang chọn. */
  function closeCell() {
    state.cellPopup?.remove();
    state.local?.card(null);
    unpickCell();
  }

  function pickCell(id) {
    const c = state.grid?.cells.find((x) => x.id === id);
    if (!c) return;
    closeCell();
    state.grid.picked = id;
    updateGrid();
    if (state.local) state.local.card(cellCard(c));
    else {
      state.cellPopup.setLngLat([c.x, c.y]).setDOMContent(cellCard(c)).addTo(state.map);
      // Màn hẹp: thẻ nằm ở nửa dưới khung bản đồ, đưa ô vừa chọn lên nửa trên
      if (window.matchMedia("(max-width: 700px)").matches)
        state.map.easeTo({ center: [c.x, c.y], offset: [0, -state.map.getContainer().clientHeight * 0.3] });
    }
  }

  async function loadGrid(zoomTo) {
    const run = ++state.gridRun;
    const status = $("#grid-status"), check = $("#grid-check"), cafes = $("#grid-cafes");
    if (!$("#grid-enabled").checked) {
      closeCell();
      state.grid = null;
      check.hidden = true;
      status.textContent = "Lớp đang tắt.";
    } else {
      if (!cafes.reportValidity()) return;
      status.textContent = "Đang tải lưới…";
      try {
        const q = new URLSearchParams({ school_m: $("#grid-school").value });
        if (cafes.value !== "") q.set("max_cafes", cafes.value);
        const { cells, total, holdout: h } = await getJSON("/coffee/grid?" + q);
        if (run !== state.gridRun) return;
        closeCell();
        state.grid = { cells, total, picked: "" };
        status.textContent = cells.length ? fmt(cells.length) + "/" + fmt(total) + " ô phù hợp. Bấm một ô để xem chi tiết."
          : "Không có ô phù hợp. Hãy nới điều kiện.";
        check.textContent = "Kiểm chứng: nhóm " + fmt(h.top) + " ô điểm cao nhất chứa " + fmt(h.hits) + "/" + fmt(h.sample)
          + " điểm chuỗi đã tách riêng, trên " + fmt(h.area_pct, 1) + "% diện tích. "
          + (h.hit_pct <= h.area_pct ? "Điểm ô chưa chỉ ra được nơi các chuỗi chọn mở, chỉ nên dùng để chọn chỗ đi khảo sát."
            : "Mẫu nhỏ, chưa chứng minh khả năng sinh lời.");
        check.hidden = !h.sample;
      } catch (err) {
        if (run !== state.gridRun) return;
        closeCell();
        state.grid = null;
        check.hidden = true;
        status.textContent = err.message.startsWith("503") ? "Máy chủ chưa có dữ liệu lưới Cầu Giấy."
          : "Không tải được lưới. Tắt rồi bật lại lớp để thử lại.";
      }
    }
    if (zoomTo && state.grid) state.fitted = true;  // địa giới tải xong sau thì không kéo khung nhìn đi chỗ khác
    renderLegend();
    updatePaint();
    syncGeocoder();
    updateGrid(zoomTo);
  }

  // Cụm chỉ gồm một nhóm thì mang màu nhóm đó, gồm nhiều nhóm thì xám
  const poiGroup = () => state.visibleCats.length === 1 && CATS.find((c) => c.id === state.visibleCats[0]);
  const poiColour = () => poiGroup()?.color || "#4A5A55";

  function updatePois() {
    // Lọc trước khi đưa vào bản đồ: bộ lọc của lớp không đổi được số trong cụm
    const pois = { type: "FeatureCollection",
      features: (state.pois || EMPTY).features.filter((f) => state.visibleCats.includes(f.properties.category)) };
    if (state.local) state.local.pois(pois, CATS, poiColour());
    const map = state.map;
    if (!state.ready) return;
    const src = map.getSource("pois");
    if (src) src.setData(pois);
    if (map.getLayer("pois-clusters")) map.setPaintProperty("pois-clusters", "circle-color", poiColour());
  }

  function updateDraw() {
    const map = state.map;
    if (!state.ready) return;
    const d = state.draft;
    const feats = d.map((c) => ({ type: "Feature", properties: {}, geometry: { type: "Point", coordinates: c } }));
    if (d.length >= 2)
      feats.push({ type: "Feature", properties: {},
        geometry: { type: "LineString", coordinates: state.closed ? [...d, d[0]] : d } });
    if (state.closed && d.length >= 3)
      feats.push({ type: "Feature", properties: {}, geometry: { type: "Polygon", coordinates: [[...d, d[0]]] } });
    const src = map.getSource("draw");
    if (src) src.setData({ type: "FeatureCollection", features: feats });
  }

  function fitToData() {
    if (state.fitted || !state.ready || !state.areas) return;
    const b = bboxOf(state.areas);
    if (!b) return;
    state.map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 24, duration: 0 });
    state.fitted = true;
  }

  // ---------- chọn địa bàn: tô viền, bay tới, nạp hồ sơ bằng HTMX ----------
  function loadProfile() {
    htmx.ajax("GET", "/ui/regions/" + encodeURIComponent(state.selected) + "/profile",
      { target: "#profile", values: { group: $('#start-form [name="group"]').value } });
  }

  /** Đổi cấp địa giới đang vẽ; cấp chưa có dữ liệu thì giữ nguyên. */
  function showLevel(level) {
    const picker = $("#area-level");
    if (!level || picker.value === level || ![...picker.options].some((o) => o.value === level)) return;
    picker.value = level;
    picker.dispatchEvent(new Event("change"));
  }

  function selectArea(code, opts) {
    opts = opts || {};
    closeCell();
    state.selected = code;
    const area = state.allAreas?.features.find((f) => f.properties.geo_code === code);
    showLevel(area?.properties.level);
    updatePaint();
    const sel = $("#selected-code");
    if (sel) sel.value = code;
    showWard(code);
    // Đang làm ở tab Vị trí thì giữ nguyên tab, chỉ đổi xã/phường của form gợi ý
    const tab = $("#tab-profile");
    if (tab && !$("#tab-site")?.checked) tab.checked = true;
    if (window.htmx) {
      loadProfile();
    }
    if (opts.fly && state.local) state.local.fit(code);
    if (opts.fly && state.map) {
      let center = opts.center;
      if (!center && state.areas) {
        const f = state.areas.features.find((x) => x.properties.geo_code === code);
        if (f) center = [f.properties.lng, f.properties.lat];
      }
      // Tỉnh và cả nước rộng hơn khung nhìn của một phường: thu vừa ranh giới
      const wide = ["tinh", "quoc_gia"].includes(area?.properties.level) && bboxOf({ features: [area] });
      if (wide) state.map.fitBounds([[wide[0], wide[1]], [wide[2], wide[3]]], { padding: 24 });
      else if (center) state.map.flyTo({ center, zoom: 13.5, essential: true });
    }
  }

  // ---------- phân tích vị trí: gợi ý địa điểm, vùng phục vụ, chỉ đường ----------
  const busy = () => state.drawing || Boolean(state.picking);

  /** Tìm địa chỉ cho ô của WeMap, chỉ trong Hà Nội. API bản 2 mà SDK dùng chỉ khớp tên đã gõ đủ ("Mỹ Đị"
      không ra Mỹ Đình) và tìm cả nước, nên ghép thêm autocomplete bản 1 của WeMap. */
  function hanoiSearch(base) {
    const box = { min_lon: 105.28, max_lon: 106.02, min_lat: 20.56, max_lat: 21.39 };
    const fold = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/[đĐ]/g, "d").toLowerCase();
    async function exact(text) {
      const found = await base.search(text, { limit: 8, language: "vi", bounded: 1,
        viewbox: [box.min_lon, box.max_lat, box.max_lon, box.min_lat].join(",") });
      return found.filter((r) => r.address.includes("Hà Nội")).map((r) => {
        const ward = r.address.split(", ").find((part) => /^(Phường|Xã) /.test(part));
        return ward && ward !== r.place_name ? { ...r, place_name: r.place_name + ", " + ward } : r;
      });
    }
    async function complete(text) {
      const url = new URL("https://apis.wemap.asia/geocode-1/autocomplete");
      const args = { text, key: CFG.wemapToken, size: 10, "focus.point.lon": 105.8, "focus.point.lat": 21.02 };
      for (const [k, v] of Object.entries(box)) args["boundary.rect." + k] = v;
      for (const [k, v] of Object.entries(args)) url.searchParams.set(k, v);
      const r = await fetch(url);
      if (!r.ok) return [];
      // Mã vùng HN là Hà Nội; bản ghi quận, huyện cũ mang mã khác nên cũng bị bỏ
      return ((await r.json()).features || []).filter((f) => /, HN, /.test(f.properties.label)).map((f) => {
        const place = f.properties.label.split(", HN, ")[0];
        return { id: String(f.properties.id), place_name: place, address: place + ", Hà Nội", center: f.geometry.coordinates };
      });
    }
    async function lookup(text) {
      if (text.length < 2) return [];
      const parts = await Promise.allSettled([exact(text), complete(text)]);
      const q = fold(text), seen = new Set();
      // Trùng tên, tên bắt đầu bằng chữ gõ, tên có chứa, còn lại; trùng tên thì gần trung tâm đứng trước
      const rank = (r) => {
        const name = fold(r.place_name.split(",")[0]);
        if (name === q) return Math.hypot(r.center[0] - 105.8, r.center[1] - 21.02) - 1;
        return name.startsWith(q) ? 1 : name.includes(q) ? 2 : 3;
      };
      return parts.flatMap((p) => p.value || [])
        .filter((r) => {
          const key = fold(r.place_name.split(",")[0]) + r.center.map((v) => Number(v).toFixed(3));
          return !seen.has(key) && seen.add(key);
        })
        .sort((x, y) => rank(x) - rank(y)).slice(0, 7);
    }
    let latest;
    return { ...base, async search(text) {
      const mine = latest = lookup(text.trim());
      const found = await mine;
      if (mine !== latest) return latest;  // chữ gõ trước về muộn thì không đè lên chữ đang gõ
      return $(".we-geocoder-input-field")?.value === text ? found : [];  // đã chọn nơi hoặc đã xóa ô
    } };
  }

  /** WeGeocoder tra ngược địa chỉ ở mỗi cú bấm: ẩn nó khi đang chấm điểm hoặc bật lưới 250 m
      để khỏi che thẻ của ô, che bản đồ và tốn lượt gọi. */
  function syncGeocoder() {
    if (!state.geocoder) return;
    if (busy() || state.grid) {
      state.geocoder.clear();
      state.geocoder.hide();
    } else {
      // Chờ cú bấm hiện tại đi hết các hàm xử lý rồi mới hiện lại
      setTimeout(() => { if (!busy() && !state.grid) state.geocoder.show(); }, 0);
    }
  }

  function showWard(code) {
    const input = $("#site-ward");
    if (!input) return;
    const area = state.areas?.features.find((f) => f.properties.geo_code === code);
    if (input.value !== (code || "")) markStale("#site-recs");
    input.value = code || "";
    document.dispatchEvent(new CustomEvent("research-ward",{detail:code}));
    $("#site-ward-name").textContent = code ? area?.properties.name || code : "chưa chọn";
  }

  /** Lựa chọn đã khác lúc tính: giữ kết quả cũ nhưng ghi rõ là cũ (CSS hiện lời nhắc). */
  function markStale(selector) {
    const el = $(selector);
    if (el?.childElementCount) el.dataset.stale = "";
  }

  function updateSiteLayers() {
    renderLegend();
    updatePaint();
    if (state.grid) updateGrid();
    const straight = straightLine();
    state.local?.sites(state.zones, state.rings, state.route, ZONE_COLORS,
      state.markers.sites.map((s) => s.at), state.points, straight);
    if (!state.ready) return;
    state.map.getSource("site-zones")?.setData(state.zones);
    state.map.getSource("site-rings")?.setData(state.rings);
    state.map.getSource("site-route")?.setData(state.route);
    state.map.getSource("site-straight")?.setData(straight);
  }

  /** Đoạn thẳng nối A và B trên bản đồ; rỗng khi chưa đủ hai điểm. */
  function straightLine() {
    const { a, b } = state.points;
    return a && b ? { type: "FeatureCollection",
      features: [{ type: "Feature", properties: {}, geometry: { type: "LineString", coordinates: [a, b] } }] } : EMPTY;
  }

  /** Khoảng cách đường chim bay A–B theo công thức haversine, bán kính Trái Đất 6.371 km. */
  function renderDistance() {
    const { a, b } = state.points, el = $("#site-distance");
    el.hidden = !(a && b);
    if (el.hidden) return;
    const rad = Math.PI / 180;
    const h = Math.sin((b[1] - a[1]) * rad / 2) ** 2
      + Math.cos(a[1] * rad) * Math.cos(b[1] * rad) * Math.sin((b[0] - a[0]) * rad / 2) ** 2;
    const m = 2 * 6371000 * Math.asin(Math.sqrt(h));
    el.textContent = "Đường thẳng A–B: " + (m < 1000 ? fmt(m) + " m"
      : new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 }).format(m / 1000) + " km");
  }

  /** Địa chỉ gần điểm vừa đặt, hỏi WeMap. Lỗi thì giữ nguyên tọa độ, không ghi lỗi gốc vì URL có khóa. */
  async function showAddress(which, at) {
    if (!state.map || CFG.offlineSdk || !CFG.wemapToken) return;
    try {
      const provider = window.wemapgl.weGeoCoderProvider({ version: 2, apiKey: CFG.wemapToken });
      const found = await provider.reverse(at, { language: "vi" });
      if (state.points[which] !== at || !found?.address) return;  // điểm đã đổi trong lúc chờ
      const address = found.address.replace(/, Thành phố Hà Nội(, \d+)?, Việt Nam$/, "");
      const small = document.createElement("small");
      small.textContent = $("#site-" + which).textContent;
      $("#site-" + which).replaceChildren("Gần " + address + " (WeMap)", small);
    } catch { /* đã có tọa độ */ }
  }

  function clearRoute() {
    state.routeRun++;
    state.route = EMPTY;
    $("#site-route").replaceChildren();
    delete $("#site-route").dataset.stale;
    $("#site-route-form").removeAttribute("aria-busy");
  }

  function clearZones() {
    htmx.trigger("#site-zones-form", "htmx:abort");
    state.zones = EMPTY;
    $("#site-zones").replaceChildren();
    delete $("#site-zones").dataset.stale;
  }

  /** Danh sách kiểm tra thuộc về đúng điểm A lúc lập, nên A đổi thì bỏ cả kết quả đã ghi. */
  function clearChecks() {
    htmx.trigger("#site-checks-form", "htmx:abort");
    state.checks = {};
    $("#site-checks").replaceChildren();
    delete $("#site-checks").dataset.stale;
  }

  function setPicking(which) {
    state.picking = which;
    $$("[data-pick]").forEach((b) => {
      b.textContent = b.dataset.pick === which ? "Bỏ chọn" : "Chọn trên bản đồ";
    });
    if (which) $("#site-hint").textContent = "Bấm lên bản đồ để đặt điểm " + which.toUpperCase() + ".";
    else if (state.map) $("#site-hint").textContent = "Kéo điểm A, B trên bản đồ để chỉnh vị trí.";
    if (state.map) state.map.getCanvas().style.cursor = busy() ? "crosshair" : "";
    syncGeocoder();
  }

  function pin(text, kind) {
    const el = document.createElement("div");
    el.className = "site-pin " + kind;
    el.textContent = text;
    return el;
  }

  /** Đặt điểm A hoặc B (null để xóa). Điểm đổi thì kết quả cũ không còn đúng, nên xóa luôn. */
  function setPoint(which, at) {
    state.points[which] = at && at.map((v) => Number(v.toFixed(6)));
    const p = state.points[which];
    $("#panel-site").toggleAttribute("data-has-" + which, Boolean(p));
    $("#site-" + which).textContent = p ? "Vĩ độ " + p[1] + ", kinh độ " + p[0] : "chưa chọn";
    if (which === "a") {
      const link = $("#site-studio");
      link.hidden = !p;
      if (p) link.href = "/studio#sites&" + new URLSearchParams({
        category: $('#site-recs-form [name="category"]').value, site: p + ",Cửa hàng A" });
      state.rings = EMPTY;
      document.dispatchEvent(new CustomEvent("point-a",{detail:p}));
      $("#site-lng").value = p ? p[0] : "";
      $("#site-lat").value = p ? p[1] : "";
      clearZones();
      clearChecks();
    }
    clearRoute();
    renderDistance();
    if (p) showAddress(which, p);
    if (state.map) {
      let marker = state.markers[which];
      if (!p) {
        marker?.remove();
        state.markers[which] = null;
      } else if (marker) {
        marker.setLngLat(p);
      } else {
        const el = pin(which.toUpperCase(), which);
        el.title = which === "a" ? "Cửa hàng (kéo để chỉnh)" : "Điểm đi (kéo để chỉnh)";
        el.addEventListener("click", (e) => { if (!busy()) e.stopPropagation(); });
        marker = new window.wemapgl.Marker({ element: el, draggable: true }).setLngLat(p).addTo(state.map);
        marker.on("dragend", () => setPoint(which, marker.getLngLat().toArray()));
        state.markers[which] = marker;
      }
    }
    updateSiteLayers();
  }

  function fitSites(coords) {
    const b = bboxOf({ features: [{ geometry: { coordinates: coords } }] });
    if (b && state.map) state.map.fitBounds([[b[0], b[1]], [b[2], b[3]]], {
      padding: { top: 90, right: 50, bottom: 60, left: 50 }, maxZoom: 16 });
  }

  /** Đánh số các điểm gợi ý vừa được HTMX nạp vào danh sách. */
  function drawSites() {
    state.markers.sites.forEach((s) => s.marker?.remove());
    state.markers.sites = $$("#site-recs [data-site]").map((li) => {
      const at = [Number(li.dataset.lng), Number(li.dataset.lat)];
      let marker = null;
      if (state.map) {
        const el = pin(li.dataset.rank, "site");
        el.title = "Bấm để đặt làm cửa hàng (A)";
        el.addEventListener("click", (e) => {
          if (busy()) return;
          e.stopPropagation();
          setPoint("a", at);
        });
        marker = new window.wemapgl.Marker({ element: el }).setLngLat(at).addTo(state.map);
      }
      return { at, marker };
    });
    updateSiteLayers();
    if (state.markers.sites.length) fitSites(state.markers.sites.map((s) => s.at));
  }

  function readGeo(selector) {
    const el = $(selector + " [data-geo]");
    return el ? JSON.parse(el.dataset.geo) : EMPTY;
  }

  function showRoute(fc) {
    state.route = fc;
    updateSiteLayers();
    if (fc.features.length) fitSites(fc.features.map((f) => f.geometry.coordinates));
  }

  /** Tuyến ô tô: gọi Route API v2 qua provider của WeMap SDK, chỉ khi người dùng bấm. */
  async function wemapRoute(from, to) {
    const run = ++state.routeRun;
    const form = $("#site-route-form"), out = $("#site-route");
    const line = (text, cls) => {
      const p = document.createElement("p");
      p.className = cls || "";
      p.textContent = text;
      return p;
    };
    form.setAttribute("aria-busy", "true");
    out.replaceChildren(line("Đang hỏi WeMap…", "hint"));
    try {
      const provider = window.wemapgl.weRoutingProvider({ version: 2, apiKey: CFG.wemapToken });
      const [best] = await provider.getRoute([from, to], { profile: "driving", language: "vi" });
      if (run !== state.routeRun) return;
      const minutes = Math.max(1, Math.round(best.duration / 60));
      const list = document.createElement("ol");
      list.className = "site-steps";
      best.steps.forEach((s) => {
        const li = document.createElement("li");
        li.textContent = s.instruction + (s.distance ? " (" + fmt(s.distance) + " m)" : "");
        list.append(li);
      });
      const details = document.createElement("details");
      const summary = document.createElement("summary");
      summary.textContent = "Chỉ dẫn từng chặng (" + best.steps.length + ")";
      details.append(summary, list);
      const head = document.createElement("strong");
      head.textContent = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 2 }).format(best.distance / 1000)
        + " km · khoảng " + fmt(minutes) + " phút ô tô";
      out.replaceChildren(head, details, line("Nguồn: WeMap Route API. © WeMap · © OpenStreetMap contributors", "hint"));
      showRoute({ type: "FeatureCollection",
        features: [{ type: "Feature", properties: {}, geometry: best.geometry }] });
    } catch {
      // Không ghi lỗi gốc ra trang hay console: URL trong lỗi có thể chứa khóa.
      if (run !== state.routeRun) return;
      out.replaceChildren(line("WeMap chưa trả được tuyến. Thử lại, hoặc chọn đi bộ, xe máy trên mạng OSM nội bộ.", "error"));
    } finally {
      if (run === state.routeRun) form.removeAttribute("aria-busy");
    }
  }

  function bindSites() {
    if (!$("#panel-site")) return;
    document.addEventListener("point-rings", (e) => {
      state.rings = { type: "FeatureCollection", features: e.detail.map((r) => ({
        type: "Feature", properties: { radius: r.radius_m }, geometry: r.geometry })) };
      updateSiteLayers();
    });
    $$("[data-pick]").forEach((b) => b.addEventListener("click", () => {
      if (state.drawing) clearDraw();
      setPicking(state.picking === b.dataset.pick ? null : b.dataset.pick);
    }));
    $("#site-clear").addEventListener("click", () => {
      setPicking(null);
      htmx.trigger("#site-recs-form", "htmx:abort");
      $("#site-recs").replaceChildren();
      drawSites();
      setPoint("a", null);
      setPoint("b", null);
    });
    for (const name of ["recs", "zones", "route"])
      $("#site-" + name + "-form").addEventListener("change", () => markStale("#site-" + name));
    // Ngành hàng quyết định đối thủ nào nằm trong danh sách kiểm tra
    $('#site-recs-form [name="category"]').addEventListener("change", () => markStale("#site-checks"));
    $("#site-checks").addEventListener("change", (e) => {
      const { check } = e.target.dataset;
      if (!check) return;
      if (e.target.value) state.checks[check] = e.target.value;
      else delete state.checks[check];
    });
    $("#site-recs").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-use]");
      const li = btn?.closest("[data-site]");
      if (li) setPoint(btn.dataset.use, [Number(li.dataset.lng), Number(li.dataset.lat)]);
    });
    $("#site-route-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const { a, b } = state.points;
      clearRoute();
      updateSiteLayers();
      if (!a || !b) {
        const p = document.createElement("p");
        p.className = "error";
        p.textContent = "Chọn cả cửa hàng (A) và điểm đi (B) trước.";
        $("#site-route").replaceChildren(p);
        return;
      }
      const mode = $("#site-route-mode").value;
      if (mode === "car") { if (CFG.wemapToken) wemapRoute(b, a); return; }
      // Mỗi lượt một khung riêng: phản hồi cũ về muộn sẽ rơi vào khung đã bị gỡ khỏi trang.
      const slot = document.createElement("div");
      slot.className = "site-route-slot";
      slot.textContent = "Đang tìm tuyến…";
      $("#site-route").replaceChildren(slot);
      htmx.ajax("POST", "/ui/route", { target: slot, source: slot,
        values: { origin: b.join(","), destination: a.join(","), mode } });
    });
    document.body.addEventListener("htmx:afterSwap", (e) => {
      const t = e.detail.target;
      delete t.dataset.stale;
      if (t.id === "site-recs") drawSites();
      else if (t.id === "site-zones") {
        state.zones = readGeo("#site-zones");
        updateSiteLayers();
        if (state.zones.features.length) fitSites(state.zones.features.map((f) => f.geometry.coordinates));
      } else if (t.id === "site-checks") {
        for (const el of $$("#site-checks [data-check]")) el.value = state.checks[el.dataset.check] || "";
      } else if (t.classList.contains("site-route-slot") && t.isConnected) showRoute(readGeo("#site-route"));
    });
  }

  // ---------- dự án: lưu và mở lại lựa chọn (không lưu kết quả tính) ----------
  const DRAFT = "vmm.draft";
  const VIEW = "vmm.view";  // lựa chọn đang xem, giữ trong thẻ này khi sang trang khác rồi quay về
  const PROJECT_FIELDS = {
    group: '#start-form [name="group"]',
    budget: '#start-form [name="budget"]',
    category: '#site-recs-form [name="category"]',
    radius_m: '#site-recs-form [name="radius_m"]',
    zone_mode: '#site-zones-form [name="mode"]',
    zone_direction: '#site-zones-form [name="direction"]',
    route_mode: "#site-route-mode",
  };
  const COMPANY_LAYERS = new Set(["VAB", "CIE", "F", "G", "Q", "restored", "NZL", "T", "area"]);
  const MARKET_SOURCES = new Set(["osm", "merged", "strict"]);
  const MAX_POLYGON_POINTS = 200;

  function readViewport() {
    if (state.map) {
      const c = state.map.getCenter?.();
      const z = state.map.getZoom?.();
      if (!c || !Number.isFinite(c.lng) || !Number.isFinite(c.lat) || !Number.isFinite(z)) return null;
      const lng = ((((c.lng + 180) % 360) + 360) % 360) - 180;
      const lat = Math.min(90, Math.max(-90, c.lat));
      const vp = {
        center: [Number(lng.toFixed(6)), Number(lat.toFixed(6))],
        zoom: Number(Math.min(22, Math.max(0, z)).toFixed(2)),
      };
      const b = state.map.getBounds?.();
      if (b) {
        const w = Number(b.getWest().toFixed(6)), s = Number(b.getSouth().toFixed(6));
        const e = Number(b.getEast().toFixed(6)), n = Number(b.getNorth().toFixed(6));
        if ([w, s, e, n].every(Number.isFinite) && w >= -180 && e <= 180 && s >= -90 && n <= 90 && w < e && s < n)
          vp.bounds = [w, s, e, n];
      }
      return vp;
    }
    const box = state.local?.bounds?.();
    if (Array.isArray(box) && box.length === 4 && box.every(Number.isFinite)) {
      const [w, s, e, n] = box.map((v) => Number(v.toFixed(6)));
      if (w >= -180 && e <= 180 && s >= -90 && n <= 90 && w < e && s < n) {
        const lng = Number(((w + e) / 2).toFixed(6));
        const lat = Number(((s + n) / 2).toFixed(6));
        const zoom = Number(Math.min(22, Math.max(0, Math.log2(360 / Math.max(1e-4, e - w)))).toFixed(2));
        return { center: [lng, lat], zoom, bounds: [w, s, e, n] };
      }
    }
    return null;
  }

  function readPolygon() {
    if (!state.closed || state.draft.length < 3 || state.draft.length > MAX_POLYGON_POINTS) return null;
    const ring = state.draft.map(([lng, lat]) => [Number(lng.toFixed(6)), Number(lat.toFixed(6))]);
    return { type: "Polygon", coordinates: [[...ring, ring[0]]] };
  }

  function readCompanies() {
    if (!$("#company-layers")) return null;
    const layers = [...new Set(
      $$('#company-layers input[type="checkbox"]:checked')
        .map((x) => x.value)
        .filter((v) => COMPANY_LAYERS.has(v))
    )];
    const mode = $("#company-verified")?.getAttribute("aria-pressed") === "true" ? "V"
      : $("#company-strong")?.getAttribute("aria-pressed") === "true" ? "VA" : "";
    const ward = $("#company-ward")?.value || "";
    const q = ($("#company-query")?.value || "").replace(/[\x00-\x1f]/g, "").slice(0, 100);
    return { layers, mode, ward, q };
  }

  function readMarket() {
    const form = $("#market-filters");
    if (!form) return null;
    const getVal = (name) => form.elements.namedItem(name)?.value ?? "";
    const score = Number(getVal("min_score") || 0);
    const batch = Number(getVal("batch") || 0);
    return {
      enabled: Boolean($("#market-enabled")?.checked),
      layer: getVal("layer") || "business",
      ward: getVal("ward") || "",
      q: String(getVal("q") || "").replace(/[\x00-\x1f]/g, "").slice(0, 100),
      batch: [0, 1, 2].includes(batch) ? batch : 0,
      min_score: Number.isFinite(score) ? Math.min(1, Math.max(0, score)) : 0,
      source:getVal("source"), year:getVal("year"),
      heat: Boolean($("#outlet-heat")?.checked),
    };
  }

  function readProject() {
    const p = { kind: "map", ward: state.selected || null, a: state.points.a, b: state.points.b };
    p.ward_name = p.ward ? $("#site-ward-name").textContent : "";
    p.weights = Object.fromEntries($$('#rank-form input[type="range"]').map((x) => [x.name, Number(x.value)]));
    p.pins = $$('#rank-results [name="pin"]').filter((x) => x.type === "hidden" || x.checked).map((x) => x.value);
    for (const [key, selector] of Object.entries(PROJECT_FIELDS)) p[key] = $(selector).value;
    p.radius_m = Number(p.radius_m);
    p.budget = Number(p.budget);
    p.checks = state.checks;
    p.viewport = readViewport();
    p.polygon = readPolygon();
    p.companies = readCompanies();
    p.market = readMarket();
    p.research_layer = $("#supply-points")?.value || "";
    const srcVal = $("#market-source")?.value;
    p.market_source = MARKET_SOURCES.has(srcVal) ? srcVal : "osm";
    return p;
  }

  function addPins(codes) {
    for (const code of codes) {
      const pin = document.createElement("input");
      pin.type = "hidden"; pin.name = "pin"; pin.value = code;
      $("#rank-results").append(pin);
    }
  }

  /** Điền form trước khi HTMX gửi lượt xếp hạng đầu tiên, nên bảng hiện ra đã đúng trọng số và danh sách so sánh. */
  function fillProject(p) {
    for (const input of $$('#rank-form input[type="range"]'))
      if (!input.disabled && p.weights && input.name in p.weights) input.value = p.weights[input.name];
    addPins(p.pins || []);
    for (const [key, selector] of Object.entries(PROJECT_FIELDS)) {
      const el = $(selector);
      if (!el) continue;
      const option = [...el.options].find((o) => o.value === String(p[key]));
      if (option && !option.disabled) el.value = option.value;
    }
    const sourceEl = $("#market-source");
    if (sourceEl && MARKET_SOURCES.has(p.market_source)) {
      const option = [...sourceEl.options].find((o) => o.value === p.market_source);
      if (option && !option.disabled) sourceEl.value = option.value;
    }
    openTab(p.tab || "tab-site");
  }

  function openTab(id) {
    const tab = $$(".tab-input").find((x) => x.id === id);
    if (tab) tab.checked = true;
  }

  function compareAreas(codes) {
    $$('#rank-results [name="pin"]').forEach((x) => { x.checked = false; if (x.type === "hidden") x.remove(); });
    addPins(codes);
    $("#tab-rank").checked = true;
    $(".panel.right").scrollTop = 0;
    htmx.trigger("#rank-form", "input");
  }

  /** Liên kết từ trang Phân tích: /#ward=…, #compare=mã,mã, #a=lng,lat, #cell=…, #firm=…&at=lng,lat.
      Lựa chọn nằm sau dấu # nên không gửi lên máy chủ. */
  function readLink() {
    const q = new URLSearchParams(location.hash.slice(1));
    const spot = (key) => {
      const at = (q.get(key) || "").split(",").map(Number);
      return at.length === 2 && at[0] >= 104 && at[0] <= 107 && at[1] >= 20 && at[1] <= 22 ? at : null;
    };
    const codes = (key) => (q.get(key) || "").split(",").filter((c) => /^[\w-]{1,20}$/.test(c));
    return { ward: codes("ward")[0], compare: codes("compare"), a: spot("a"), at: spot("at"),
      cell: q.get("cell"), firm: q.get("firm")?.slice(0, 100) };
  }

  function focusOn(at) {
    state.fitted = true;
    if (state.local) state.local.focusPoint(at[0], at[1], true);
    else state.map?.jumpTo({ center: at, zoom: 16 });
  }

  /** Mở nhóm lớp chứa phần tử; màn hình nhỏ thì chuyển sang tab Lớp. */
  function showLayers(el) {
    const group = el.closest("details");
    group.open = true;
    $("#tab-layers").checked = true;
    group.scrollIntoView();
  }

  async function openLink(link) {
    if (link.compare.length > 1) return;  // đã điền trước lượt xếp hạng đầu tiên
    if (link.ward && state.areas?.features.some((f) => f.properties.geo_code === link.ward)) {
      selectArea(link.ward, { fly: true });
      state.fitted = true;
    } else if (link.a) {
      $("#tab-site").checked = true;
      setPoint("a", link.a);
      focusOn(link.a);
    } else if (link.cell) {
      const box = $("#grid-enabled");
      box.checked = true;
      showLayers(box);
      await loadGrid(true);
      const c = state.grid?.cells.find((x) => x.id === link.cell);
      if (!c) return;
      state.map?.jumpTo({ center: [c.x, c.y], zoom: 14.5 });
      pickCell(c.id);
    } else if (link.firm && link.at) focusOn(link.at);
  }

  function restoreViewport(vp) {
    if (!vp || !Array.isArray(vp.center) || vp.center.length !== 2) return false;
    const [lng, lat] = vp.center;
    const zoom = Number(vp.zoom);
    if (!Number.isFinite(lng) || !Number.isFinite(lat) || !Number.isFinite(zoom)) return false;
    if (lng < -180 || lng > 180 || lat < -90 || lat > 90) return false;
    const safeZoom = Math.min(22, Math.max(0, zoom));
    if (state.map) {
      state.map.jumpTo({ center: [lng, lat], zoom: safeZoom });
      state.fitted = true;
      return true;
    }
    if (state.local) {
      state.local.focusPoint(lng, lat, safeZoom >= 14);
      state.fitted = true;
      return true;
    }
    return false;
  }

  function restorePolygon(poly) {
    const ring = poly?.type === "Polygon" && Array.isArray(poly.coordinates?.[0]) ? poly.coordinates[0] : null;
    if (!ring || ring.length < 4 || ring.length > MAX_POLYGON_POINTS + 1) return;
    const open = ring.slice(0, -1);
    const valid = open.every((pt) =>
      Array.isArray(pt) && pt.length === 2 && Number.isFinite(pt[0]) && Number.isFinite(pt[1])
      && pt[0] >= -180 && pt[0] <= 180 && pt[1] >= -90 && pt[1] <= 90
    );
    if (!valid) return;
    state.drawing = false;
    state.draft = open.map(([lng, lat]) => [Number(lng), Number(lat)]);
    state.closed = true;
    updateDraw();
    renderDrawButtons();
    if (window.htmx && $("#region-result")) {
      const closed = { type: "Polygon", coordinates: [[...state.draft, state.draft[0]]] };
      htmx.ajax("POST", "/ui/survey-count", { target: "#region-result", values: { polygon: JSON.stringify(closed) } });
    }
  }

  function restoreCompanies(c) {
    const box = $("#company-layers");
    if (!c || !box) return;
    const toggles = $$('#company-layers input[type="checkbox"]');
    const query = $("#company-query");
    const ward = $("#company-ward");
    const applyFilters = () => {
      if (query) query.value = String(c.q || "").slice(0, 100);
      if (ward) {
        const code = String(c.ward || "");
        if (code && ![...ward.options].some((o) => o.value === code)) ward.add(new Option(code, code));
        ward.value = code;
      }
    };
    if (c.mode === "V" || c.mode === "VA") {
      $(c.mode === "V" ? "#company-verified" : "#company-strong")?.click();
      applyFilters();
      return;
    }
    const allowed = new Set((Array.isArray(c.layers) ? c.layers : []).filter((v) => COMPANY_LAYERS.has(v)));
    for (const t of toggles) t.checked = allowed.has(t.value);
    applyFilters();
    if (toggles.length) toggles[0].dispatchEvent(new Event("change", { bubbles: true }));
  }

  async function restoreMarket(m) {
    const form = $("#market-filters"), panel = $("#market-panel"), enabled = $("#market-enabled");
    if (!m || !form || !panel || !enabled) return;
    const heatEl = $("#outlet-heat");
    const applyValues = () => {
      const setField = (name, val) => {
        const el = form.elements.namedItem(name);
        if (!el || val == null) return;
        const str = String(val);
        if (el.tagName === "SELECT") {
          if (name === "min_score" && str !== "0" && ![...el.options].some((o) => o.value === str))
            el.add(new Option("Từ " + Number(val).toLocaleString("vi-VN"), str));
          if ([...el.options].some((o) => o.value === str)) el.value = str;
        } else {
          el.value = str;
        }
      };
      setField("layer", m.layer);
      setField("ward", m.ward || "");
      setField("q", String(m.q || "").slice(0, 100));
      setField("batch", m.batch ?? 0);
      setField("min_score", m.min_score ?? 0);
      if (heatEl) heatEl.checked = Boolean(m.heat);
    };
    const finish = async () => {
      applyValues();
      await window.marketCatalogue.syncFacets(m.source||"",m.year||"");
      enabled.checked = Boolean(m.enabled);
      enabled.dispatchEvent(new Event("change"));
    };
    const hasCustom = Boolean(
      m.enabled || (m.layer && m.layer !== "business") || m.ward || m.q || m.batch || m.min_score || m.heat || m.source || m.year
    );
    if (!hasCustom) {
      enabled.checked = false;
      if (heatEl) heatEl.checked = false;
      return;
    }
    panel.open = true;
    if (await window.prepareMarket?.()) await finish();
  }

  function restorePoints(p) {
    if (p.a) setPoint("a", p.a);
    if (p.a && Object.keys(p.checks || {}).length) {
      state.checks = { ...p.checks };
      $("#site-checks-form").requestSubmit();
    }
    if (p.b) setPoint("b", p.b);
  }

  function showProject(p) {
    restoreCompanies(p.companies);
    const hasViewport = Boolean(
      p.viewport && Array.isArray(p.viewport.center) && p.viewport.center.length === 2
    );
    const points = [p.a, p.b].filter(Boolean);
    restorePoints(p);
    if (p.ward) selectArea(p.ward, { fly: !hasViewport && (Boolean(state.local) || !points.length) });
    if (p.polygon) restorePolygon(p.polygon);
    const restoredView = hasViewport && restoreViewport(p.viewport);
    if (!restoredView && points.length) fitSites(points);
    if (restoredView || points.length || p.ward) state.fitted = true;  // giữ khung nhìn của dự án khi nền tải xong
    if (["cafe","alleys"].includes(p.research_layer)) {
      const overlay = $("#supply-points");
      overlay.value = p.research_layer;
      overlay.dispatchEvent(new Event("change"));
    }
    restoreMarket(p.market);
    if (p.tab) openTab(p.tab);  // chọn địa bàn ở trên đã chuyển sang tab Hồ sơ
  }

  function readView() {
    try {
      return JSON.parse(sessionStorage.getItem(VIEW));
    } catch {
      return null;
    }
  }

  function keepView() {
    if (!state.shown) return;  // rời đi khi chưa nạp xong: giữ bản trước, không ghi đè bằng form trống
    try {
      sessionStorage.setItem(VIEW, JSON.stringify({ ...readProject(), tab: $(".tab-input:checked")?.id }));
    } catch { /* trình duyệt chặn lưu: quay về thì chọn lại */ }
  }

  /** Mở bằng liên kết tới một nơi cụ thể: nơi đó được ưu tiên, phần còn lại lấy từ lựa chọn trước. */
  function mergeView(view, link) {
    if (!link.a) restorePoints(view);
    if (link.ward || !location.hash || !view.ward) return;
    const tab = $(".tab-input:checked").id;
    selectArea(view.ward);
    openTab(tab);
  }

  function takeDraft() {
    try {
      const draft = JSON.parse(sessionStorage.getItem(DRAFT));
      sessionStorage.removeItem(DRAFT);
      return draft;
    } catch {
      return null;
    }
  }

  function bindProject() {
    document.body.addEventListener("htmx:configRequest", (e) => {
      if (e.detail.elt.id === "project-form") e.detail.parameters.content = JSON.stringify(readProject());
    });
    document.body.addEventListener("htmx:afterSwap", (e) => {
      // Chưa đăng nhập: giữ lựa chọn trong tab này để quay lại sau khi đăng nhập không phải làm lại
      if (e.detail.target.id !== "project-state" || !$('#project-state [data-denied="login_required"]')) return;
      try {
        sessionStorage.setItem(DRAFT, JSON.stringify({ ...readProject(), name: $("#project-name").value }));
      } catch { /* trình duyệt chặn lưu: chỉ mất bản nháp */ }
    });
  }

  // ---------- vẽ vùng khảo sát ----------
  function renderDrawButtons() {
    const start = $("#draw-start"), finish = $("#draw-finish"), clear = $("#draw-clear");
    if (!start) return;
    start.hidden = state.drawing || state.closed;
    finish.hidden = !state.drawing;
    finish.disabled = state.draft.length < 3;
    finish.textContent = "Hoàn tất (" + state.draft.length + " điểm)";
    clear.hidden = !(state.drawing || state.closed);
    if (state.map) {
      state.map.getCanvas().style.cursor = busy() ? "crosshair" : "";
      if (state.drawing) state.map.doubleClickZoom.disable(); else state.map.doubleClickZoom.enable();
      syncGeocoder();
    }
  }

  function clearDraw() {
    state.drawing = false; state.closed = false; state.draft = [];
    const out = $("#region-result");
    if (out) out.replaceChildren();
    updateDraw(); renderDrawButtons();
  }

  function finishDraw() {
    if (state.draft.length < 3) return;
    state.drawing = false; state.closed = true;
    updateDraw(); renderDrawButtons();
    const polygon = { type: "Polygon", coordinates: [[...state.draft, state.draft[0]]] };
    htmx.ajax("POST", "/ui/survey-count", { target: "#region-result", values: { polygon: JSON.stringify(polygon) } });
  }

  // ---------- khởi tạo bản đồ (bước 1-2 của quy trình tích hợp WeMap) ----------
  // A blocked base style cannot emit style.load. Leave the SDK once and let
  // the server render the local map without embedding the browser credential.
  let styleTimer, leavingSdk = false;
  function useLocalMap(reason) {
    if (leavingSdk) return;
    const target = new URL($("#local-map-link")?.href || "/?map=local", location.origin);
    target.searchParams.set("reason", reason);
    target.hash = location.hash;
    leavingSdk = true;
    state.ready = false;
    clearTimeout(styleTimer);
    const previous = state.map;
    state.map = null;
    try {
      previous?.remove();
    } finally {
      location.replace(target);
    }
  }

  function watchStyle() {
    clearTimeout(styleTimer);
    styleTimer = setTimeout(() => {
      if (!state.ready) useLocalMap("network");
    }, 18000);
  }

  function initMap() {
    if ($("#local-map")) {
      state.local = window.localCompanyMap(selectArea, pickCell);
      return;
    }
    if (!$("#map")) return;
    if ((!CFG.offlineSdk && !CFG.wemapToken) || !window.wemapgl) {
      useLocalMap("sdk");
      return;
    }
    const gl = window.wemapgl;
    let map;
    try {
      map = new gl.Map({
        ...(CFG.offlineSdk ? {
          style: {version: 8, sources: {}, layers: [
            {id: "paper", type: "background", paint: {"background-color": "#edf2ee"}}
          ]}
        } : {
          accessToken: CFG.wemapToken,
          style: "wemap://" + CFG.wemapStyle + "/style.json"
        }),
        container: "map",
        center: [105.8, 21.0],
        zoom: 11,
      });
    } catch {
      useLocalMap("sdk");
      return;
    }
    state.map = map;
    watchStyle();
    let geocoderAdded = false;
    // Bước 6: tìm kiếm, đổi style. Bọc try để lỗi plugin không làm hỏng cả bản đồ.
    try {
      map.addControl(new gl.NavigationControl(), "bottom-right");
      map.addControl(new gl.ScaleControl(), "bottom-left");
      // Use a text selector instead of preloading signed thumbnails for every style.
      if (!CFG.offlineSdk) $("#wemap-style").value = CFG.wemapStyle;
      $("#wemap-style")?.addEventListener("change", (event) => {
        const id = event.target.value;
        if (!["osm-bright", "osm-liberty", "mapbox-bright"].includes(id)) return;
        state.ready = false;
        watchStyle();
        $("#sdk-status").textContent = "Đang đổi nền WeMap…";
        // Full reload guarantees style.load and reinstalls application sources.
        map.setStyle("wemap://" + id + "/style.json", { diff: false });
      });
    } catch {
      console.warn("Không thêm được điều khiển WeMap.");
    }
    map.on("error", (ev) => {
      if (leavingSdk) return;
      const status = Number(ev?.error?.status);
      if ([401, 403, 429].includes(status)) {
        useLocalMap(String(status));
      } else if (!state.ready) {
        useLocalMap("network");
      }
    });

    let roads = EMPTY;
    const roadViewport = window.createRoadLayer((data) => {
      roads = data;
      if (state.ready) map.getSource("hanoi-streets")?.setData(data);
    });
    function refreshRoads() {
      if (!state.ready) return;
      const b = map.getBounds();
      roadViewport([b.getWest(), b.getSouth(), b.getEast(), b.getNorth()]);
    }
    map.on("moveend", refreshRoads);
    map.on("resize", refreshRoads);
    // Bước 3-4: Source + Layer, tô màu bằng expressions. Thêm lại sau mỗi lần đổi style.
    map.on("style.load", () => {
      if (leavingSdk) return;
      clearTimeout(styleTimer);
      $("#sdk-status").textContent = CFG.offlineSdk ? "WeMap SDK · nền nội bộ" : "Đã nạp nền WeMap";
      if (!CFG.offlineSdk && !geocoderAdded) {
        try {
          const geocoder = new gl.WeGeocoder({
            provider: hanoiSearch(gl.weGeoCoderProvider({ version: 2, apiKey: CFG.wemapToken })),
            placeholder: "Tìm địa chỉ trên WeMap",
            debounce: 350,
          });
          map.addControl(geocoder, "top-left");
          geocoderAdded = true;
          state.geocoder = geocoder;
          syncGeocoder();
          // Đóng thẻ địa chỉ thì bỏ luôn danh sách gợi ý về muộn đang nằm sau thẻ (xem app.css)
          map.getContainer().addEventListener("click", (ev) => {
            const list = $(".we-geocoder-result-container");
            if (list && ev.target.closest?.(".we-geocoder-x")) list.style.display = "none";
          }, true);
          // Menu chuột phải của WeMap: "Đường đi từ đây" đặt điểm B, "Đường đi tới đây" đặt điểm A
          for (const [name, which] of [["directions:from", "b"], ["directions:to", "a"]])
            geocoder.on(name, (ev) => {
              $("#tab-site").checked = true;
              setPoint(which, ev.lngLat);
            });
        } catch {
          $("#sdk-status").textContent += ". Tìm địa chỉ chưa sẵn sàng.";
        }
      }
      ensureLayers(map);
      ensureSiteLayers(map);
      if (!map.getSource("hanoi-streets")) {
        map.addSource("hanoi-streets", { type: "geojson", data: roads });
        map.addLayer({ id: "hanoi-streets", type: "line", source: "hanoi-streets",
          paint: {
            "line-width": ["case", ["get", "alley"], 2, 1.3],
            "line-color": ["case", ["get", "alley"], "#bf4a0c", "#536873"]
          }
        }, "pois-circle");
      }
      state.ready = true;
      refreshRoads();
      updateAreas(); updateGrid(); updatePois(); updateDraw();
      fitToData();
    });

    const companyHit = window.installCompanyLayers(map, gl, busy, () => state.ready);
    // Bước 5: tương tác với feature.
    const popup = new gl.Popup({ closeButton: false, closeOnClick: false, offset: 8 });
    state.cellPopup = new gl.Popup({ closeButton: true, closeOnClick: false, maxWidth: "280px" });
    state.cellPopup.on("close", unpickCell);
    const cellAt = (point) => state.grid && map.getLayer("grid-fill")
      ? map.queryRenderedFeatures(point, { layers: ["grid-fill"] })[0]?.properties : null;
    // Lớp vẽ sau nằm trên nên xét trước
    const clusterAt = (point) => {
      if (!state.ready) return null;
      const company = window.mapClusters.at(map, point, "company");
      if (company) return { source: "company-points", feature: company, label: "Doanh nghiệp", unit: " vị trí" };
      const poi = window.mapClusters.at(map, point, "pois");
      return poi && { source: "pois", feature: poi, label: poiGroup()?.label || "Điểm quan tâm", unit: " điểm" };
    };
    map.on("mousemove", "areas-fill", (e) => {
      if (busy()) return;
      const cluster = clusterAt(e.point);
      if (cluster) {
        map.getCanvas().style.cursor = "pointer";
        const tip = document.createElement("div"), title = document.createElement("strong");
        tip.className = "map-tip";
        title.textContent = cluster.label;
        tip.append(title, fmt(cluster.feature.properties.point_count) + cluster.unit + ". Bấm để phóng to.");
        popup.setLngLat(e.lngLat).setDOMContent(tip).addTo(map);
        return;
      }
      if (companyHit(e.point)) { popup.remove(); return; }
      map.getCanvas().style.cursor = "pointer";
      const p = e.features?.[0]?.properties || {}, cell = cellAt(e.point);
      const ind = indicatorDef();
      const div = document.createElement("div"), name = document.createElement("strong");
      div.className = "map-tip";
      name.textContent = (cell ? cell.label.split(": ")[0] : p.name) || "";
      div.append(name, cell ? cell.label.split(": ")[1] : typeof p.v === "number"
        ? ind.label + ": " + fmt(p.v, Number(ind.digits || 0)) + " " + ind.unit : ind.label + ": chưa có dữ liệu");
      popup.setLngLat(e.lngLat).setDOMContent(div).addTo(map);
    });
    map.on("mouseleave", "areas-fill", () => {
      map.getCanvas().style.cursor = busy() ? "crosshair" : "";
      popup.remove();
    });
    map.on("click", "areas-fill", (e) => {
      if (busy() || clusterAt(e.point) || companyHit(e.point)) return;
      if (map.getLayer?.("research") && map.queryRenderedFeatures(e.point, {layers:["research"]}).length) return;
      const cell = cellAt(e.point);
      if (cell) { popup.remove(); pickCell(cell.id); return; }
      const f = e.features && e.features[0];
      if (f) selectArea(f.properties.geo_code);
    });
    map.on("click", (e) => {
      if (state.picking) {
        const which = state.picking;
        setPicking(null);
        setPoint(which, [e.lngLat.lng, e.lngLat.lat]);
        return;
      }
      if (!state.drawing) {
        const cluster = clusterAt(e.point);
        if (cluster) { popup.remove(); window.mapClusters.open(map, cluster.source, cluster.feature); }
        // Bấm bản đồ chỉ để chọn: không cho WeGeocoder tra địa chỉ, mở thẻ che bản đồ rồi phóng tới mức
        // không còn thấy ranh giới phường. Muốn tra địa chỉ thì dùng ô tìm của WeMap.
        // Hàm này chạy trước hàm của WeGeocoder; syncGeocoder() hiện lại ô tìm sau cú bấm.
        if (state.geocoder) { state.geocoder.hide(); syncGeocoder(); }
        return;
      }
      state.draft.push([e.lngLat.lng, e.lngLat.lat]);
      updateDraw(); renderDrawButtons();
    });
  }

  // ---------- điều khiển ở bảng bên trái ----------
  function bindControls() {
    $$('input[name="indicator"]').forEach((el) =>
      el.addEventListener("change", () => { state.indicator = el.value; updateAreas(); }));
    const op = $("#opacity");
    if (op) op.addEventListener("input", () => { state.opacity = Number(op.value); updatePaint(); updateGrid(); });
    $$('input[name="cat"]').forEach((el) =>
      el.addEventListener("change", () => {
        state.visibleCats = $$('input[name="cat"]:checked').map((x) => x.value);
        updatePois();
        loadPois();
      }));

    $("#grid-enabled").addEventListener("change", () => loadGrid(true));
    $("#grid-form").addEventListener("change", () => { if ($("#grid-enabled").checked) loadGrid(); });
    $("#grid-form").addEventListener("submit", (e) => e.preventDefault());

    const start = $("#draw-start"), finish = $("#draw-finish"), clear = $("#draw-clear");
    if (start) start.addEventListener("click", () => { clearDraw(); setPicking(null); state.drawing = true; renderDrawButtons(); });
    if (finish) finish.addEventListener("click", finishDraw);
    if (clear) clear.addEventListener("click", clearDraw);

    // Đổi nhóm khách, ngân sách: hồ sơ đang mở và danh sách xác minh đều dựa vào hai lựa chọn này
    $("#start-form").addEventListener("change", () => {
      markStale("#site-checks");
      if (state.selected) loadProfile();
    });
    document.addEventListener("click", (e) => {
      const next = e.target.closest("[data-tab-to]");
      if (next) {
        const tab = $("#" + next.dataset.tabTo);
        tab.checked = true;
        tab.focus({ preventScroll: true });
        $(".panel.right").scrollTop = 0;
      }
      const compare = e.target.closest("[data-compare]");
      if (compare) compareAreas(compare.dataset.compare.split(","));
    });

    // Nút có data-select-area (kết quả tìm kiếm, tên trong bảng xếp hạng) được HTMX chèn vào sau,
    // nên bắt sự kiện ở document.
    document.addEventListener("click", (e) => {
      const down = e.target.closest("[data-show-level]");
      if (down) showLevel(down.dataset.showLevel);
      const btn = e.target.closest("[data-select-area]");
      if (!btn) return;
      const lng = parseFloat(btn.dataset.lng), lat = parseFloat(btn.dataset.lat);
      selectArea(btn.dataset.selectArea, {
        fly: true, center: Number.isFinite(lng) && Number.isFinite(lat) ? [lng, lat] : null,
      });
      if (btn.hasAttribute("data-clear-search")) {
        const s = $("#search");
        if (s) s.value = "";
        const r = $("#search-results");
        if (r) r.replaceChildren();
      }
    });
  }

  // ---------- nạp dữ liệu ----------
  async function loadPois() {
    if (state.pois || state.loadingPois || !state.visibleCats.length) return;
    state.loadingPois = true;
    try {
      const result = {type: "FeatureCollection", features: []};
      let page;
      do {
        page = await getJSON("/pois?limit=8000&hanoi_only=true&offset=" + result.features.length);
        if (page.has_more && !page.features.length) throw new Error("Thiếu trang dữ liệu POI");
        result.features.push(...page.features);
      } while (page.has_more);
      state.pois = result;
      updatePois();
      $("#poi-error").hidden = true;
    } catch {
      $("#poi-error").hidden = false;
    } finally {
      state.loadingPois = false;
    }
  }

  async function loadData() {
    loadPois();
    try {
      const areas = await getJSON("/regions");
      state.allAreas = areas;
      // Render one level at a time so a province never obscures its wards.
      const picker = $("#area-level");
      for (const [id, name] of [["xa_phuong", "Xã, phường Hà Nội"], ["tinh", "Tỉnh, thành phố"], ["quoc_gia", "Việt Nam"]]) {
        const size = areas.features.filter(f => f.properties.level === id).length;
        if (size) picker.add(new Option(name + " (" + size + ")", id));
      }
      $("#area-picker").hidden = picker.length < 2;
      const changeLevel = () => {
        state.areas = picker.value
          ? { ...areas, features: areas.features.filter(f => f.properties.level === picker.value) }
          : areas;
        state.fitted = false;
        updateAreas();
        fitToData();
      };
      picker.addEventListener("change", changeLevel);
      function resetCity() {
        picker.selectedIndex = 0;
        state.selected = null;
        showWard("");
        changeLevel();
        state.local?.fit("");
      }
      for (const id of ["company-city", "company-verified", "company-strong"])
        $("#" + id).addEventListener("click", resetCity);
      const ward = $("#company-ward");
      function focusWard() {
        const code = ward.value;
        if (code && picker.value !== "xa_phuong") {
          picker.selectedIndex = 0;
          changeLevel();
        }
        if (code) selectArea(code);
        else { state.selected = null; showWard(""); updatePaint(); }
        state.local?.fit(code);
        if (state.ready) {
          const b = bboxOf({ features: state.areas.features.filter(f => !code || f.properties.geo_code === code) });
          if (b) state.map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 40, duration: 0 });
        }
      }
      ward.addEventListener("change", focusWard);
      changeLevel();
      if (ward.value) focusWard();
    } catch {
      showMapError("Không tải được địa giới. Kiểm tra kết nối tới backend rồi tải lại trang.");
    } finally {
      $("#map-loading").hidden = true;
    }
  }

  bindControls();
  bindSites();
  bindProject();
  window.addEventListener("pagehide", keepView);
  const draft = takeDraft();
  const params = new URLSearchParams(location.search);
  const view = CFG.project || draft ? null : readView();
  const plain = !location.hash && [...params.keys()].every((k) => k === "map" || k === "reason");
  const project = CFG.project || draft || (plain ? view : null);
  if (project) fillProject(project);
  if (!CFG.project && draft) $("#project-name").value = draft.name;
  initMap();
  window.installExpansion?.(state,bboxOf);
  const mode = params.get("companies");
  const link = project ? null : readLink();
  if (link && view) fillProject({ ...view, tab: "tab-start", pins: link.compare.length > 1 ? [] : view.pins });
  if (link?.compare.length > 1) {
    // Điền trước khi HTMX gửi lượt xếp hạng đầu, nếu không kết quả lượt đó xóa mất danh sách
    addPins(link.compare);
    $("#tab-rank").checked = true;
  }
  if (mode === "all" || link?.firm) $("#company-city").click();
  if (link?.firm) {
    // Bấm nút trên xóa ô tìm, nên điền mã hồ sơ sau; dữ liệu tải xong thì lọc theo ô này
    $("#company-query").value = link.firm;
    showLayers($("#company-layers"));
  }
  window.setupResearch?.(state,selectArea);
  document.addEventListener("supply-reset",()=>{clearZones();state.markers.sites.forEach(s=>s.marker?.remove());state.markers.sites=[];updateSiteLayers();});
  if (!mode && !project && !link?.firm && !location.search.includes("layer=") && $("#company-layers[data-city-default]")) {
    document.addEventListener("market-areas-ready",()=>window.defaultDirectory?.(),{once:true});
  }
  renderDrawButtons();
  loadData().then(() => {
    if (project) showProject(project);
    else {
      if (view) mergeView(view, link);
      openLink(link);
    }
    state.shown = Boolean(state.areas);
    document.dispatchEvent(new Event("market-areas-ready"));
  });
})();
