// Local rendering for the main page when no WeMap token is configured.
// Reuse the exact feature groups and label renderer from company-layers.js.
window.localCompanyMap = (selectArea, pickCell) => {
  "use strict";
  const get = (id) => document.getElementById(id);
  const svg = get("local-map").querySelector("svg");
  const popup = get("local-popup");
  const shapes = get("local-areas");
  const dots = get("local-dots");
  const lines = get("local-lines");
  const format = (n) => n.toLocaleString("vi-VN");
  const node = (tag, attrs) => {
    const el = document.createElementNS(svg.namespaceURI, tag);
    for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
    return el;
  };
  // A local metric plane for the Hanoi viewport. Source coordinates remain WGS84.
  const project = ([x, y]) => [(x - 105.8) * 103960, (21 - y) * 110720];
  const line = (ring) => "M" + ring.map((pt) => project(pt).map(Math.round).join(",")).join(" ");
  const byCode = new Map();
  const roads = get("local-roads");
  const roadViewport = window.createRoadLayer((collection) => {
    const fragment = document.createDocumentFragment();
    for (const { properties: p, geometry: g } of collection.features) {
      const path = node("path", {
        d: g.type === "LineString" ? line(g.coordinates) : g.coordinates.map(line).join(""),
        class: p.alley ? "alley" : "street",
      });
      const title = node("title", {});
      title.textContent = (p.name || "Chưa có tên") + " · " + p.highway;
      path.append(title);
      fragment.append(path);
    }
    roads.replaceChildren(fragment);
  });
  let currentWard = "", box, selected, showGroup, previousUnit;
  let viewport;
  function view(next) {
    if (!next || !next.width || !next.height) return;
    box = next;
    svg.setAttribute("viewBox", [box.x, box.y, box.width, box.height].join(" "));
    const unit = Math.max(box.width / Math.max(1, svg.clientWidth), box.height / Math.max(1, svg.clientHeight));
    const x = box.x + box.width / 2, y = box.y + box.height / 2;
    const dx = unit * svg.clientWidth / 2, dy = unit * svg.clientHeight / 2;
    viewport = [105.8 + (x - dx) / 103960, 21 - (y + dy) / 110720,
      105.8 + (x + dx) / 103960, 21 - (y - dy) / 110720];
    roadViewport(viewport);
    svg.dispatchEvent(new Event("market-viewport"));
    if (unit === previousUnit) return;
    previousUnit = unit;
    // Nhìn cả thành phố thì chấm nhỏ để còn thấy lớp chỉ số; phóng gần thì chấm lớn dần.
    const size = unit > 60 ? 1.3 : unit > 20 ? 2 : 3;
    dots.style.setProperty("--pin", unit * size + "px");
    dots.style.setProperty("--ref", unit > 60 ? 0.2 : unit > 20 ? 0.55 : 0.85);
    dots.style.setProperty("--shared", unit * size * 1.45 + "px");
    get("local-pois").style.strokeWidth = unit * (size + 1) + "px";
    lines.style.display = unit > 45 ? "none" : "";
  }
  function fit(code) {
    fitTo(byCode.get(code) || (byCode.size ? shapes : dots));
  }
  function fitTo(target) {
    const b = target.getBBox();
    view({ x: b.x - b.width * 0.05, y: b.y - b.height * 0.05, width: b.width * 1.1, height: b.height * 1.1 });
  }
  function zoom(factor, x, y) {
    if (!box || (factor < 1 && box.width * factor < 80) || (factor > 1 && box.width * factor > 3000000)) return;
    x ??= box.x + box.width / 2;
    y ??= box.y + box.height / 2;
    view({ x: x + (box.x - x) * factor, y: y + (box.y - y) * factor,
      width: box.width * factor, height: box.height * factor });
  }
  new ResizeObserver(() => view(box)).observe(svg);
  get("local-plus").onclick = () => zoom(0.65);
  get("local-minus").onclick = () => zoom(1.5);
  get("local-home").onclick = () => {
    popup.hidden = true;
    fit("");
  };
  popup.querySelector("button").onclick = () => { popup.hidden = true; };
  svg.addEventListener("wheel", (event) => {
    const transform = svg.getScreenCTM();
    if (!transform?.a || event.ctrlKey || !box) return;
    event.preventDefault();
    const p = new DOMPoint(event.clientX, event.clientY).matrixTransform(transform.inverse());
    zoom(event.deltaY < 0 ? 0.8 : 1.25, p.x, p.y);
  }, { passive: false });
  let start, moved = false;
  svg.addEventListener("pointerdown", (e) => {
    const scale = svg.getScreenCTM()?.a;
    if (!box || e.button !== 0 || !scale) return;
    moved = false;
    start = { x: e.clientX, y: e.clientY, box, scale };
  });
  svg.addEventListener("pointermove", (e) => {
    if (!start || !e.buttons) return;
    const dx = e.clientX - start.x, dy = e.clientY - start.y;
    if (!moved && Math.hypot(dx, dy) < 5) return;
    moved = true;
    svg.setPointerCapture(e.pointerId);
    view({ ...start.box, x: start.box.x - dx / start.scale, y: start.box.y - dy / start.scale });
  });
  svg.onpointerup = svg.onpointercancel = () => { start = null; };
  svg.onclick = (event) => {
    if (moved || event.detail > 1) return;
    const { key, code, cell } = event.target.dataset;
    popup.hidden = !key;
    if (cell) return pickCell(cell);
    if (key) {
      showGroup(key, popup.querySelector("div"));
      popup.scrollTop = 0;
    } else if (code) selectArea(code);
  };
  function highlight(code, opacity) {
    shapes.style.fillOpacity = opacity;
    selected = code;
    for (const [id, el] of byCode) el.classList.toggle("selected", id === selected);
  }
  function areas(fc, breaks, palette, empty, opacity) {
    const first = byCode.size !== fc.features.length || fc.features.some(f => !byCode.has(f.properties.geo_code));
    if (first) {
      byCode.clear();
      shapes.replaceChildren();
      popup.hidden = true;
    }
    for (const f of fc.features) {
      const { geo_code: code, name, v } = f.properties;
      let path = byCode.get(code);
      if (!path) {
        const geom = f.geometry;
        if (!geom || !["Polygon", "MultiPolygon"].includes(geom.type)) continue;
        const rings = geom.type === "Polygon" ? geom.coordinates : geom.coordinates.flat();
        path = node("path", { d: rings.map((r) => line(r) + "Z").join(""), "data-code": code });
        const title = node("title", {});
        title.textContent = name;
        path.append(title);
        shapes.append(path);
        byCode.set(code, path);
      }
      path.setAttribute("fill", Number.isFinite(v) ? palette[breaks.filter((t) => v >= t).length] : empty);
    }
    highlight(selected, opacity);
    if (first) fit(currentWard);
  }
  function pois(fc, visible, categories) {
    const group = get("local-pois");
    group.replaceChildren();
    for (const { id, color } of categories.filter((c) => visible.includes(c.id))) {
      const d = fc.features.filter((f) => f.properties.category === id)
        .map((f) => "M" + project(f.geometry.coordinates).join(",") + "h0.01").join("");
      if (d) group.append(node("path", { d, stroke: color, "stroke-linecap": "round" }));
    }
  }
  // Lưới 250 m: colour là hàm trả màu theo điểm của ô, zoomTo để canh khung vào lưới.
  function grid(fc, colour, opacity, picked, zoomTo) {
    const group = get("local-grid");
    group.style.fillOpacity = opacity;
    group.replaceChildren(...fc.features.map(({ geometry: g, properties: p }) => {
      const rings = g.type === "Polygon" ? g.coordinates : g.coordinates.flat();
      const path = node("path", { d: rings.map((r) => line(r) + "Z").join(""), fill: colour(p.score),
        "fill-rule": "evenodd", "data-cell": p.id,
        class: (p.weak ? "weak" : "") + (p.id === picked ? " selected" : "") });
      const title = node("title", {});
      title.textContent = p.label;
      path.append(title);
      return path;
    }));
    // Ô đang chọn vẽ sau cùng để viền không bị ô bên cạnh che
    const top = group.querySelector(".selected");
    if (top) group.append(top);
    if (zoomTo && fc.features.length) fitTo(group);
  }
  function card(content) {
    popup.hidden = !content;
    if (!content) return;
    popup.querySelector("div").replaceChildren(content);
    popup.scrollTop = 0;
  }
  // Kết quả phân tích vị trí: vùng phục vụ, tuyến đường, điểm gợi ý và hai điểm A, B.
  function sites(zones, route, colors, spots, points, straight) {
    const group = get("local-sites");
    group.replaceChildren();
    for (const { geometry: g, properties: p } of zones.features) {
      const rings = g.type === "Polygon" ? g.coordinates : g.coordinates.flat();
      group.append(node("path", { d: rings.map((r) => line(r) + "Z").join(""), fill: colors[p.minutes],
        "fill-opacity": 0.45, "fill-rule": "evenodd", stroke: colors[p.minutes], "stroke-width": 1.5 }));
    }
    for (const { geometry: g } of straight.features)
      group.append(node("path", { d: line(g.coordinates), stroke: "#202b28", "stroke-width": 2,
        "stroke-dasharray": "5 4", class: "straight" }));
    for (const { geometry: g } of route.features)
      group.append(node("path", { d: line(g.coordinates), stroke: "#b5482f", "stroke-width": 4 }));
    for (const [at, stroke] of [...spots.map((at) => [at, "#5b6962"]), [points.a, "#b5482f"], [points.b, "#202b28"]])
      if (at) group.append(node("path", { d: "M" + project(at).join(",") + "h0.01", stroke,
        "stroke-width": 13, "stroke-linecap": "round" }));
  }
  window.installLocalCompanyLayers((features, routes, segments, sites, code, fill) => {
    popup.hidden = true;
    showGroup = fill;
    const fragment = document.createDocumentFragment();
    let positions = 0;
    for (const { geometry, properties: p } of features) {
      const [cx, cy] = project(geometry.coordinates);
      const pin = node("circle", { cx, cy, "data-key": p.key, fill: p.area ? "none" : p.color,
        class: (p.area ? "sample" : p.count > 1 ? "shared" : "single") + (p.ref ? " ref" : "") });
      if (!p.area) positions++;
      fragment.append(pin);
    }
    dots.replaceChildren(fragment);
    lines.replaceChildren();
    for (const group of [routes, segments]) {
      const d = group.flatMap(({ geometry: g }) =>
        g.type === "MultiLineString" ? g.coordinates.map(line) : [line(g.coordinates)]).join("");
      lines.append(node("path", { d, stroke: group === routes ? "#d97706" : "#8052b2",
        "stroke-dasharray": group === routes ? "none" : "4 3" }));
    }
    get("local-count").textContent = format(sites) + " hồ sơ · " + format(positions) + " vị trí";
    if (currentWard !== code || !box) {
      currentWard = code;
      fit(code);
    }
  });
  function focusPoint(lon, lat, detail) {
    if (!box) return;
    const [x, y] = project([lon, lat]);
    const width = detail ? 850 : Math.max(60, box.width / 3);
    const height = detail ? 850 : Math.max(60, box.height / 3);
    view({ x: x - width / 2, y: y - height / 2, width, height });
  }
  return { areas, highlight, pois, sites, grid, card, fit, focusPoint, project, bounds: () => viewport };
};
