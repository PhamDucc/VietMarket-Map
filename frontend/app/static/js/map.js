/*
 * VietMarket Map: tệp JavaScript duy nhất của ứng dụng.
 * Chỉ điều khiển bản đồ WeMap GL JS và lấy dữ liệu từ JSON API (/api/v1).
 * Mọi nghiệp vụ (tính điểm, đếm, hồ sơ) nằm ở backend; các bảng bên cạnh do HTMX nạp từ /ui/*.
 */
(function () {
  "use strict";

  const CFG = window.APP_CONFIG || {};
  const API = CFG.apiBase || "/api/v1";
  const CATS = CFG.cats || [];
  const INDICATORS = CFG.indicators || [];
  const EMPTY = { type: "FeatureCollection", features: [] };
  const RAMP = ["#F3E9DC", "#E2C9A6", "#C79A6A", "#9C6639", "#5E3416"];
  const NO_DATA = "#E3E7E8";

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
    drawing: false,
    draft: [],
    closed: false,
    fitted: false,        // chỉ tự canh khung bản đồ theo dữ liệu một lần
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

  /** Ngưỡng chia lớp theo phân vị; đã loại trùng, tăng dần. */
  function quantileBreaks(values, classes) {
    classes = classes || 5;
    const v = values.filter(Number.isFinite).sort((a, b) => a - b);
    if (v.length < 2) return [];
    const out = [];
    for (let i = 1; i < classes; i++) {
      const q = v[Math.min(v.length - 1, Math.floor((i * v.length) / classes))];
      if (out.length === 0 || q > out[out.length - 1]) out.push(q);
    }
    return out.filter((t) => t > v[0]);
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
    if (!state.areas) return { fc: EMPTY, missing: 0 };
    const feats = state.areas.features.map((f) => {
      const v = f.properties[state.indicator];
      return { ...f, properties: { ...f.properties, v: typeof v === "number" ? v : null } };
    });
    const vals = feats.map((f) => f.properties.v).filter((v) => typeof v === "number");
    state.breaks = quantileBreaks(vals);
    return { fc: { type: "FeatureCollection", features: feats }, missing: feats.length - vals.length };
  }

  // ---------- chú giải ----------
  function renderLegend(missing) {
    const el = $("#legend");
    if (!el) return;
    if (!state.areas || state.areas.features.length === 0) { el.hidden = true; return; }
    const ind = indicatorDef();
    const digits = Number(ind.digits || 0);
    const colors = classColors(state.breaks.length);
    const b = state.breaks;
    el.replaceChildren();
    const title = document.createElement("strong");
    title.textContent = ind.label + " ";
    const unit = document.createElement("small");
    unit.textContent = "(" + ind.unit + ")";
    const rows = document.createElement("div");
    rows.className = "legend-rows";
    const row = (color, text) => {
      const d = document.createElement("div");
      const i = document.createElement("i");
      i.style.background = color;
      d.append(i, text);
      rows.append(d);
    };
    colors.forEach((c, i) => {
      const lo = i === 0 ? null : b[i - 1];
      const hi = i === b.length ? null : b[i];
      row(c, lo === null ? "< " + fmt(hi, digits) : hi === null ? "≥ " + fmt(lo, digits)
        : fmt(lo, digits) + " – " + fmt(hi, digits));
    });
    if (missing > 0) row(NO_DATA, "chưa có dữ liệu (" + missing + " địa bàn)");
    const note = document.createElement("p");
    note.textContent = ind.note;
    const src = document.createElement("p");
    src.textContent = (CFG.wemapToken ? "© WeMap · " : "") + "© OpenStreetMap contributors. Số liệu từ dữ liệu mở có thể thiếu hoặc lệch.";
    el.append(title, unit, rows, note, src);
    el.hidden = false;
  }

  function showMapError(msg) {
    const el = $("#map-error");
    if (!el) return;
    el.textContent = msg;
    el.hidden = false;
  }

  // ---------- nguồn + lớp: gọi lại sau mỗi lần đổi style, vì style mới không chứa lớp của ứng dụng ----------
  function ensureLayers(map) {
    if (!map.getSource("areas")) {
      map.addSource("areas", { type: "geojson", data: EMPTY });
      map.addLayer({ id: "areas-fill", type: "fill", source: "areas",
        paint: { "fill-color": NO_DATA, "fill-opacity": 0.7 } });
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
        paint: { "circle-radius": 4, "circle-color": "#FFFFFF", "circle-stroke-color": "#2F6DA3",
                 "circle-stroke-width": 2 } });
    }
  }

  function updateAreas() {
    const { fc, missing } = areasWithValue();
    renderLegend(missing);
    if (state.local) state.local.areas(fc, state.breaks, classColors(state.breaks.length), NO_DATA, state.opacity);
    const map = state.map;
    if (!state.ready) return;
    const src = map.getSource("areas");
    if (src) src.setData(fc);
    updatePaint();
  }

  function updatePaint() {
    if (state.local) state.local.highlight(state.selected, state.opacity);
    const map = state.map;
    if (!state.ready || !map.getLayer("areas-fill")) return;
    map.setPaintProperty("areas-fill", "fill-color", fillExpression(state.breaks));
    map.setPaintProperty("areas-fill", "fill-opacity", state.opacity);
    map.setFilter("areas-selected", ["==", ["get", "geo_code"], state.selected || ""]);
  }

  function updatePois() {
    if (state.local) state.local.pois(state.pois || EMPTY, state.visibleCats, CATS);
    const map = state.map;
    if (!state.ready) return;
    const src = map.getSource("pois");
    if (src) src.setData(state.pois || EMPTY);
    if (map.getLayer("pois-circle"))
      map.setFilter("pois-circle", ["in", ["get", "category"], ["literal", state.visibleCats]]);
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
    state.map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 40, duration: 0 });
    state.fitted = true;
  }

  // ---------- chọn địa bàn: tô viền, bay tới, nạp hồ sơ bằng HTMX ----------
  function selectArea(code, opts) {
    opts = opts || {};
    state.selected = code;
    updatePaint();
    const sel = $("#selected-code");
    if (sel) sel.value = code;
    const tab = $("#tab-profile");
    if (tab) tab.checked = true;
    if (window.htmx) {
      htmx.ajax("GET", "/ui/regions/" + encodeURIComponent(code) + "/profile", { target: "#profile" });
    }
    if (opts.fly && state.local) state.local.fit(code);
    if (opts.fly && state.map) {
      let center = opts.center;
      if (!center && state.areas) {
        const f = state.areas.features.find((x) => x.properties.geo_code === code);
        if (f) center = [f.properties.lng, f.properties.lat];
      }
      if (center) state.map.flyTo({ center, zoom: 13.5, essential: true });
    }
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
      state.map.getCanvas().style.cursor = state.drawing ? "crosshair" : "";
      if (state.drawing) state.map.doubleClickZoom.disable(); else state.map.doubleClickZoom.enable();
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
      state.local = window.localCompanyMap(selectArea);
      return;
    }
    if (!$("#map")) return;
    if (!CFG.wemapToken || !window.wemapgl) {
      useLocalMap("sdk");
      return;
    }
    const gl = window.wemapgl;
    let map;
    try {
      map = new gl.Map({
        accessToken: CFG.wemapToken,
        style: "wemap://osm-bright/style.json",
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
      $("#wemap-style").addEventListener("change", (event) => {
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
      $("#sdk-status").textContent = "Đã nạp kiểu nền WeMap.";
      if (!geocoderAdded) {
        try {
          map.addControl(new gl.WeGeocoder({
            provider: gl.weGeoCoderProvider({ version: 2, apiKey: CFG.wemapToken }),
            placeholder: "Tìm địa chỉ...",
          }), "top-left");
          geocoderAdded = true;
        } catch {
          $("#sdk-status").textContent += " Tìm kiếm WeMap chưa sẵn sàng.";
        }
      }
      ensureLayers(map);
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
      updateAreas(); updatePois(); updateDraw();
      fitToData();
    });

    const companyHit = window.installCompanyLayers(map, gl, () => state.drawing, () => state.ready);
    // Bước 5: tương tác với feature.
    const popup = new gl.Popup({ closeButton: false, closeOnClick: false, offset: 8 });
    map.on("mousemove", "areas-fill", (e) => {
      if (state.drawing) return;
      if (companyHit(e.point)) { popup.remove(); return; }
      map.getCanvas().style.cursor = "pointer";
      const div = document.createElement("div");
      div.textContent = (e.features && e.features[0] && e.features[0].properties.name) || "";
      div.style.fontWeight = "600";
      popup.setLngLat(e.lngLat).setDOMContent(div).addTo(map);
    });
    map.on("mouseleave", "areas-fill", () => {
      map.getCanvas().style.cursor = state.drawing ? "crosshair" : "";
      popup.remove();
    });
    map.on("click", "areas-fill", (e) => {
      if (state.drawing || companyHit(e.point)) return;
      const f = e.features && e.features[0];
      if (f) selectArea(f.properties.geo_code);
    });
    map.on("click", (e) => {
      if (!state.drawing) return;
      state.draft.push([e.lngLat.lng, e.lngLat.lat]);
      updateDraw(); renderDrawButtons();
    });
  }

  // ---------- điều khiển ở bảng bên trái ----------
  function bindControls() {
    $$('input[name="indicator"]').forEach((el) =>
      el.addEventListener("change", () => { state.indicator = el.value; updateAreas(); }));
    const op = $("#opacity");
    if (op) op.addEventListener("input", () => { state.opacity = Number(op.value); updatePaint(); });
    $$('input[name="cat"]').forEach((el) =>
      el.addEventListener("change", () => {
        state.visibleCats = $$('input[name="cat"]:checked').map((x) => x.value);
        updatePois();
        loadPois();
      }));

    const start = $("#draw-start"), finish = $("#draw-finish"), clear = $("#draw-clear");
    if (start) start.addEventListener("click", () => { clearDraw(); state.drawing = true; renderDrawButtons(); });
    if (finish) finish.addEventListener("click", finishDraw);
    if (clear) clear.addEventListener("click", clearDraw);

    // Nút có data-select-area (kết quả tìm kiếm, tên trong bảng xếp hạng) được HTMX chèn vào sau,
    // nên bắt sự kiện ở document.
    document.addEventListener("click", (e) => {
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
        page = await getJSON("/pois?limit=8000&offset=" + result.features.length);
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
        else { state.selected = null; updatePaint(); }
        state.local?.fit(code);
        if (state.ready) {
          const b = bboxOf({ features: state.areas.features.filter(f => !code || f.properties.geo_code === code) });
          if (b) state.map.fitBounds([[b[0], b[1]], [b[2], b[3]]], { padding: 40, duration: 0 });
        }
      }
      ward.addEventListener("change", focusWard);
      changeLevel();
      if (ward.value) focusWard();
    } catch (e) {
      showMapError("Không tải được dữ liệu bản đồ: " + e.message);
    }
  }

  bindControls();
  initMap();
  const mode = new URLSearchParams(location.search).get("companies");
  if (mode === "all" || (!mode && $("#company-layers[data-city-default]"))) $("#company-city").click();
  renderDrawButtons();
  loadData();
})();
