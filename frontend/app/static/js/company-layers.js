// This panel also works when the SDK is unavailable. All requests stay on the local proxy.
(() => {
  "use strict";
  const controls = document.querySelector("#company-layers");
  if (!controls) return;
  const status = controls.querySelector("#company-status"),
    list = controls.querySelector("#company-list");
  const search = controls.querySelector("#company-query");
  const colors = { VAB: "#126653", CIE: "#4164bd", F: "#d97706", G: "#64748b", Q: "#ab3872" };
  const labels = {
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
  let request,
    rows = [],
    draw = () => {};
  const normalize = (s) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replaceAll("đ", "d");
  function describe(f) {
    const p = f.properties;
    const extra = p.recovered ? " · Suy đoán ngách" : "";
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
    const term = normalize(search.value.trim());
    const groups = new Map(),
      routes = new Map(),
      addresses = new Set(),
      guides = new Set();
    const visible = [];
    for (const f of rows) {
      const p = f.properties;
      if (
        term &&
        !normalize([p.site_id, p.name, p.address, p.registration_code, p.label].join(" ")).includes(term)
      )
        continue;
      visible.push(f);
      (p.is_address === false ? guides : addresses).add(p.site_id);
      const key = f.geometry.coordinates.join(",");
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(f);
      if (p.route)
        routes.set(JSON.stringify(p.route), { type: "Feature", properties: {}, geometry: p.route });
    }
    const dots = [];
    for (const [key, items] of groups) {
      const tier = [..."VABCIEFGQ"].find((t) => items.some((f) => f.properties.tier === t));
      const category = Object.keys(colors).find((k) => k.includes(tier));
      dots.push({
        type: "Feature",
        geometry: items[0].geometry,
        properties: { key, color: colors[category], count: items.length },
      });
    }
    draw(groups, dots, [...routes.values()]);
    fill(list, visible);
    status.textContent =
      addresses.size +
      " hồ sơ có điểm địa chỉ · " +
      guides.size +
      " hồ sơ có chỉ dẫn · " +
      groups.size +
      " vị trí. Mở danh sách để xem chi tiết.";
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
  controls.addEventListener("change", async (event) => {
    if (event.target.type !== "checkbox") return;
    request?.abort();
    const { signal } = (request = new AbortController());
    rows = [];
    render();
    status.textContent = "Đang tải dữ liệu địa phương…";
    const active = [...controls.querySelectorAll("input[type=checkbox]:checked")].map((x) => x.value);
    try {
      const batches = await Promise.all([
        page("map", active.filter((t) => t.length === 3).join(""), false, signal),
        page(
          "guides",
          active.filter((t) => t.length === 1),
          active.includes("restored"),
          signal,
        ),
      ]);
      if (signal.aborted) return;
      rows = batches.flat();
      render();
    } catch (e) {
      if (!signal.aborted)
        status.textContent = "Không tải được lớp doanh nghiệp. Kiểm tra kết nối backend rồi bật lại lớp.";
    }
  });
  search.addEventListener("input", render);
  window.installCompanyLayers = (map, gl, drawing) => {
    let groups,
      ready = false,
      popup;
    function show(e) {
      if (drawing()) return;
      const group = groups.get(e.features[0].properties.key);
      if (!group) return;
      const el = document.createElement("div");
      el.style.cssText = "max-height:230px;overflow:auto;overflow-wrap:anywhere";
      fill(el, group);
      popup?.remove();
      popup = new gl.Popup().setLngLat(group[0].geometry.coordinates).setDOMContent(el).addTo(map);
    }
    const hit = (point) =>
      ready &&
      map.getLayer("company-points") &&
      map.queryRenderedFeatures(point, { layers: ["company-points"] }).length > 0;
    draw = (data, dots, lines) => {
      groups = data;
      popup?.remove();
      if (!ready) return;
      for (const [id, features] of [
        ["company-lines", lines],
        ["company-points", dots],
      ]) {
        const source = map.getSource(id);
        const collection = { type: "FeatureCollection", features };
        if (source) source.setData(collection);
        else map.addSource(id, { type: "geojson", data: collection });
      }
      if (!map.getLayer("company-lines"))
        map.addLayer({
          id: "company-lines",
          source: "company-lines",
          type: "line",
          paint: { "line-width": 3, "line-color": colors.F },
        });
      if (!map.getLayer("company-points"))
        map.addLayer({
          id: "company-points",
          source: "company-points",
          type: "circle",
          paint: {
            "circle-radius": ["case", [">", ["get", "count"], 1], 7, 5],
            "circle-color": ["get", "color"],
            "circle-stroke-width": 1,
            "circle-stroke-color": "#fff",
          },
        });
    };
    function readyStyle() {
      ready = true;
      render();
    }
    map.on("style.load", readyStyle);
    if (map.isStyleLoaded?.()) readyStyle();
    map.on("click", "company-points", show);
    return hit;
  };
})();
