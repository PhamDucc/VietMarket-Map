// Gom cụm dùng chung cho điểm quan tâm và doanh nghiệp: nhìn xa thì gộp thành vòng tròn có số,
// phóng tới mức đường phố thì tách hết. Bản đồ WeMap để SDK tự gộp, bản đồ nội bộ gọi group().
window.mapClusters = {
  source: { cluster: true, clusterMaxZoom: 14, clusterRadius: 40 },
  radius: (n) => (n < 10 ? 11 : n < 100 ? 14 : n < 1000 ? 18 : 22),
  /** Thêm lớp <name>-clusters và <name>-count cho source đã bật cluster. */
  add(map, source, name, paint, ink) {
    const many = ["has", "point_count"];
    map.addLayer({ id: name + "-clusters", type: "circle", source, filter: many,
      paint: { "circle-radius": ["step", ["get", "point_count"], 11, 10, 14, 100, 18, 1000, 22], ...paint } });
    let style, font;
    try {
      style = map.getStyle();
      const fonts = style.layers.filter((l) => l.type === "symbol").map((l) => l.layout?.["text-font"]).filter(Boolean);
      font = fonts.find((f) => !/italic/i.test(JSON.stringify(f))) || fonts[0];
    } catch { /* không đọc được style thì bỏ số, vòng tròn vẫn dùng được */ }
    // Phông chữ phải là phông nền đang có; nền nội bộ không có phông thì chỉ vẽ vòng tròn
    if (style?.glyphs && font)
      map.addLayer({ id: name + "-count", type: "symbol", source, filter: many,
        layout: { "text-field": ["get", "point_count_abbreviated"], "text-font": font, "text-size": 12,
          "text-allow-overlap": true, "text-ignore-placement": true },
        paint: { "text-color": ink } });
  },
  /** Cụm nằm dưới con trỏ, hoặc undefined. */
  at: (map, point, name) => map.getLayer(name + "-clusters")
    && map.queryRenderedFeatures(point, { layers: [name + "-clusters"] })[0],
  open(map, source, feature) {
    map.getSource(source).getClusterExpansionZoom(feature.properties.cluster_id, (err, zoom) => {
      if (!err) map.easeTo({ center: feature.geometry.coordinates, zoom: Math.min(Math.max(zoom + 0.2, map.getZoom() + 1.5), 18) });
    });
  },
  /** Gộp các điểm {x, y} cách nhau dưới r. Trả về từng nhóm, nhóm một điểm là điểm lẻ. */
  group(points, r) {
    const cells = new Map(), groups = [];
    for (const p of points) {
      const cx = Math.floor(p.x / r), cy = Math.floor(p.y / r);
      let near, best = r;
      for (let i = cx - 1; i <= cx + 1; i++)
        for (let j = cy - 1; j <= cy + 1; j++)
          for (const g of cells.get(i + "," + j) || []) {
            const d = Math.hypot(g[0].x - p.x, g[0].y - p.y);
            if (d < best) { best = d; near = g; }
          }
      if (near) { near.push(p); continue; }
      const g = [p], key = cx + "," + cy;
      groups.push(g);
      if (cells.has(key)) cells.get(key).push(g);
      else cells.set(key, [g]);
    }
    return groups;
  },
};
// This panel also works when the SDK is unavailable. All requests stay on the local proxy.
(() => {
  "use strict";
  const controls = document.querySelector("#company-layers");
  if (!controls) return;
  const status = controls.querySelector("#company-status"),
    list = controls.querySelector("#company-list");
  const search = controls.querySelector("#company-query");
  const ward = controls.querySelector("#company-ward"),
    samples = controls.querySelector("#company-samples");
  let areas = [],
    loading = false;
  const colors = {
    NZL: "#0e7490",
    T: "#8052b2",
    D: "#93355f",
    VAB: "#126653",
    CIE: "#4164bd",
    F: "#d97706",
    G: "#64748b",
    Q: "#ab3872",
  };
  const labels = {
    N: "Số nhà lân cận",
    Z: "Địa danh",
    L: "Mốc địa bàn",
    T: "Đoạn đường tham khảo",
    V: "Đã duyệt",
    A: "Khớp OSM",
    B: "Khớp OSM",
    C: "Tham khảo",
    I: "Ước tính",
    E: "Ước tính",
    F: "Đại diện ngõ",
    G: "Lối vào",
    Q: "Cần duyệt",
  };
  let request, precision = "",
    rows = [],
    draw = () => {};
  const format = (n) => n.toLocaleString("vi-VN");
  const normalize = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replaceAll("đ", "d");
  function describe(f) {
    const p = f.properties;
    if (p.tier === "D") {
      const div = document.createElement("div");
      let header = document.createElement("strong");
      header.textContent = p.name + " · " + p.samples.length + " mẫu theo xã, chưa có tọa độ";
      div.append(header);
      for (const item of p.samples) {
        const row = document.createElement("p");
        row.textContent =
          item.name +
          " (" +
          item.site_id +
          ") · " +
          item.address +
          " · Khoản " +
          item.clause +
          ", Điều 1 NQ 1656";
        div.append(row);
      }
      return div;
    }
    const extra =
      p.tier === "T" ? " · " + p.length_m + " m dọc tuyến" : p.recovered ? " · Suy đoán ngách" : "";
    const guide = p.is_address === false ? " · " + p.label + " · Không phải điểm địa chỉ" : "";
    const div = document.createElement("p");
    div.textContent =
      p.tier +
      " · " +
      labels[p.tier] +
      extra +
      " · " +
      p.name +
      " (" +
      p.site_id +
      ") · " +
      p.address +
      guide +
      " · " +
      f.geometry.coordinates.slice().reverse().join(", ");
    return div;
  }
  function fill(el, features) {
    el.replaceChildren();
    let i = 0;
    const more = document.createElement("button");
    more.type = "button";
    more.textContent = "Xem thêm";
    function append() {
      more.remove();
      for (const f of features.slice(i, i + 20)) el.append(describe(f));
      i += 20;
      if (i < features.length) el.append(more);
    }
    more.addEventListener("click", append);
    append();
  }
  function render() {
    if (loading) return;
    const term = normalize(search.value.trim());
    const selected = ward.value,
      selectedAreas = areas.filter((r) => !selected || r.ward === selected);
    const names = new Map(selectedAreas.map((r) => [r.ward, r.name]));
    const refs = new Set(),
      codes = new Set(),
      segmentRoutes = new Map(),
      siteIds = new Set();
    const isArea = controls.querySelector('input[value="area"]').checked;
    const groups = new Map(),
      routes = new Map(),
      addresses = new Set(),
      guides = new Set();
    const visible = [];
    for (const f of rows) {
      const p = f.properties;
      if (selected && p.ward_code !== selected) continue;
      if (
        term &&
        !normalize(
          [p.site_id, p.name, p.address, p.registration_code, p.label, names.get(p.ward_code)].join(" "),
        ).includes(term)
      )
        continue;
      visible.push(f);
      const kind = "NZLT".includes(p.tier) ? refs : p.is_address === false ? guides : addresses;
      kind.add(p.site_id);
      siteIds.add(p.site_id);
      codes.add(p.ward_code);
      const key = f.geometry.coordinates.join(",");
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(f);
      if (p.route)
        (p.tier === "T" ? segmentRoutes : routes).set(JSON.stringify(p.route), {
          type: "Feature",
          properties: {},
          geometry: p.route,
        });
    }
    const positions = groups.size;
    const areaRows = [];
    if (isArea)
      for (const area of selectedAreas) {
        const matching = area.samples.filter(
          (v) => !term || normalize([v.name, v.address, v.site_id, area.name].join(" ")).includes(term),
        );
        if (!matching.length) continue;
        const group = {
          type: "Feature",
          geometry: area.area_label,
          properties: { tier: "D", ward_code: area.ward, name: area.name, samples: matching },
        };
        areaRows.push(group);
        if (area.area_label) groups.set("area/" + area.ward, [group]);
      }
    samples.hidden = !areaRows.length;
    samples.querySelector("summary").textContent =
      "Mẫu theo xã chưa có tọa độ (" + areaRows.reduce((n, r) => n + r.properties.samples.length, 0) + ")";
    fill(samples.querySelector("div"), areaRows);
    const dots = [];
    for (const [key, items] of groups) {
      const tier = [..."VABCIEFGQNZLTD"].find((t) => items.some((f) => f.properties.tier === t));
      const category = Object.keys(colors).find((k) => k.includes(tier));
      dots.push({
        type: "Feature",
        geometry: items[0].geometry,
        // ref: mốc và chỉ dẫn, không phải địa chỉ; vẽ nhỏ và nhạt hơn điểm địa chỉ
        properties: { key, area: tier === "D", ref: !"VABCIED".includes(tier), color: colors[category], count: items.length },
      });
    }
    draw(groups, dots, [...routes.values()], [...segmentRoutes.values()], siteIds.size);
    fill(list, visible);
    status.textContent =
      (precision === "V" ? "Chỉ đã duyệt · " : precision === "VA" ? "Đã duyệt và OSM mức A · " : "") +
      format(addresses.size) +
      " hồ sơ có điểm địa chỉ · " +
      format(guides.size) +
      " hồ sơ có chỉ dẫn · " +
      (refs.size ? format(refs.size) + " hồ sơ theo mốc · " : "") +
      format(positions) +
      " vị trí. Tổng " +
      format(siteIds.size) +
      " hồ sơ có điểm tại " +
      codes.size +
      " xã, phường." +
      (isArea && areaRows.length
        ? " Có dữ liệu cho " +
          new Set([...codes, ...areaRows.map((f) => f.properties.ward_code)]).size +
          " địa bàn khi tính cả mẫu theo xã."
        : "");
  }
  async function page(path, tiers, recovered, signal) {
    if (!tiers.length) return [];
    const query = new URLSearchParams({ limit: "2000" });
    for (const t of tiers) query.append("tier", t);
    if (recovered) query.set("include_recovered", "true");
    const all = [];
    for (;;) {
      query.set("offset", String(all.length));
      const response = await fetch("/api/v1/companies/" + path + "?" + query, { signal, cache: "no-store" });
      if (!response.ok) throw new Error(String(response.status));
      const batch = await response.json();
      all.push(...batch.features);
      if (!batch.has_more) return all;
      if (!batch.features.length) throw new Error("Empty page");
    }
  }
  const toggles = [...controls.querySelectorAll("input[type=checkbox]")];
  async function loadAreas(signal) {
    if (areas.length) return areas;
    const r = await fetch("/api/v1/companies/references/coverage", { signal, cache: "no-store" });
    if (!r.ok) throw new Error("Cannot load wards");
    const data = await r.json();
    return data.wards;
  }
  function setAreas(data) {
    const previous = ward.value;
    areas = data;
    ward.replaceChildren(new Option("Tất cả xã, phường", ""));
    for (const a of areas)
      ward.add(
        new Option(
          a.name +
            " · " +
            a.point_sites +
            " hồ sơ có điểm" +
            (a.sample_sites ? " · " + a.sample_sites + " mẫu xã" : ""),
          a.ward,
        ),
      );
    ward.hidden = !areas.length;
    ward.value = previous;
  }
  async function load(mode = "") {
    precision = mode;
    controls.querySelector("#company-verified").setAttribute("aria-pressed", String(mode === "V"));
    controls.querySelector("#company-strong").setAttribute("aria-pressed", String(mode === "VA"));
    request?.abort();
    const { signal } = (request = new AbortController());
    const active = toggles.filter((t) => t.checked).map((t) => t.value);
    rows = [];
    loading = false;
    samples.hidden = true;
    draw(new Map(), [], [], []);
    list.replaceChildren();
    if (!active.length && !mode) {
      setAreas([]);
      render();
      return;
    }
    loading = true;
    status.textContent = "Đang tải dữ liệu địa phương…";
    const selected = (keys) => active.filter((t) => keys.includes(t)).join("");
    try {
      const [address, guides, refs, wards] = await Promise.all([
        page("map", mode || selected(["VAB", "CIE"]), false, signal),
        page("guides", selected(["F", "G", "Q"]), active.includes("restored"), signal),
        page("references", selected(["NZL", "T"]), false, signal),
        loadAreas(signal).catch((err) => {
          if (active.some((value) => ["NZL", "T", "area"].includes(value))) throw err;
          return [];
        }),
      ]);
      if (signal.aborted) return;
      setAreas(wards);
      rows = [...address, ...guides, ...refs];
      loading = false;
      render();
    } catch (e) {
      if (!signal.aborted) {
        loading = false;
        rows = [];
        setAreas([]);
        render();
        status.textContent = "Không tải được lớp doanh nghiệp. Kiểm tra kết nối backend rồi bật lại lớp.";
      }
    }
  }
  controls.addEventListener("change", (e) => {
    if (e.target.type === "checkbox") load();
  });
  ward.addEventListener("change", render);
  for (const [id, value, mode] of [
    ["company-city", true, ""],
    ["company-clear", false, ""],
    ["company-verified", false, "V"],
    ["company-strong", false, "VA"],
  ]) {
    controls.querySelector("#" + id).addEventListener("click", () => {
      for (const t of toggles) t.checked = value;
      search.value = "";
      ward.value = "";
      load(mode);
    });
  }
  let searchTimer;
  search.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(render, 130);
  });
  window.installLocalCompanyLayers = (paint) => {
    draw = (groups, dots, lines, segments, sites = 0) => {
      paint(dots, lines, segments, sites, ward.value, (key, target) => fill(target, groups.get(key) || []));
    };
    render();
  };
  window.installCompanyLayers = (map, gl, drawing, styleReady = () => true) => {
    let groups,
      ready = false,
      popup;
    function show(e) {
      if (drawing()) return;
      const group = groups.get(e.features[0].properties.key);
      if (!group) return;
      const el = document.createElement("div");
      el.className = "company-popup";
      fill(el, group);
      popup?.remove();
      popup = new gl.Popup().setLngLat(group[0].geometry.coordinates).setDOMContent(el).addTo(map);
    }
    const shown = ["company-points", "company-areas"];
    const hit = (point) =>
      ready &&
      styleReady() &&
      map.getLayer("company-points") &&
      map.queryRenderedFeatures(point, { layers: shown }).length > 0;
    draw = (data, dots, lines, segments) => {
      groups = data;
      popup?.remove();
      if (!ready || !styleReady()) return;
      for (const [id, features] of [
        ["company-lines", lines],
        ["company-segments", segments],
        // Nhãn mẫu theo xã không phải vị trí công ty nên không gộp vào cụm
        ["company-areas", dots.filter((f) => f.properties.area)],
        ["company-points", dots.filter((f) => !f.properties.area)],
      ]) {
        const source = map.getSource(id);
        const collection = { type: "FeatureCollection", features };
        if (source) source.setData(collection);
        else map.addSource(id, { type: "geojson", data: collection,
          ...(id === "company-points" ? window.mapClusters.source : {}) });
      }
      if (!map.getLayer("company-lines"))
        map.addLayer({
          id: "company-lines",
          source: "company-lines",
          type: "line",
          paint: { "line-width": 3, "line-color": colors.F },
        });
      if (!map.getLayer("company-segments"))
        map.addLayer({
          id: "company-segments",
          source: "company-segments",
          minzoom: 13,
          type: "line",
          paint: { "line-width": 2, "line-color": colors.T, "line-dasharray": [2, 2] },
        });
      if (!map.getLayer("company-areas"))
        map.addLayer({
          id: "company-areas",
          source: "company-areas",
          type: "circle",
          paint: {
            "circle-radius": ["interpolate", ["linear"], ["zoom"], 9, 4, 12, 8, 15, 11],
            "circle-color": "rgba(255,255,255,0.3)",
            "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 9, 1.5, 13, 3],
            "circle-stroke-color": colors.D,
          },
        });
      if (!map.getLayer("company-points")) {
        map.addLayer({
          id: "company-points",
          source: "company-points",
          filter: ["!", ["has", "point_count"]],
          type: "circle",
          paint: {
            // Nhìn cả thành phố thì chấm nhỏ và nhạt để không che lớp chỉ số
            "circle-radius": ["interpolate", ["linear"], ["zoom"],
              9, ["case", ["get", "ref"], 1, [">", ["get", "count"], 1], 2, 1.5],
              12, ["case", ["get", "ref"], 2, [">", ["get", "count"], 1], 4, 3],
              15, ["case", ["get", "ref"], 4, [">", ["get", "count"], 1], 7, 5]],
            "circle-opacity": ["interpolate", ["linear"], ["zoom"],
              10, ["case", ["get", "ref"], 0.25, 0.8], 14, ["case", ["get", "ref"], 0.8, 1]],
            "circle-color": ["get", "color"],
            "circle-stroke-width": ["interpolate", ["linear"], ["zoom"], 9, 0, 13, 1],
            "circle-stroke-color": "#fff",
          },
        });
        // Nền trắng viền xanh để phân biệt với cụm điểm quan tâm (tô kín)
        window.mapClusters.add(map, "company-points", "company",
          { "circle-color": "#ffffff", "circle-stroke-color": colors.VAB, "circle-stroke-width": 2 }, colors.VAB);
      }
    };
    function readyStyle() {
      ready = true;
      render();
    }
    map.on("style.load", readyStyle);
    if (map.isStyleLoaded?.()) readyStyle();
    map.on("click", "company-areas", show);
    map.on("click", "company-points", show);
    return hit;
  };
})();
