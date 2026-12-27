"use strict";
window.marketCatalogue = (() => {
  const form = document.getElementById("market-filters");
  const format = (n) => n.toLocaleString("vi-VN");
  const input = (name) => form.elements.namedItem(name);
  function element(tag, text, cls) {
    const node = document.createElement(tag);
    node.textContent = text;
    if (cls) node.className = cls;
    return node;
  }
  const label = (row) => row.name || row.address || row.subtype.replaceAll("_", " ") || row.id;
  function price(row) {
    if (row.price == null) return ["rent", "sale"].includes(row.layer) ? "Chưa có giá" : "";
    const unit = { VND_total_sale: "đ · giá rao bán", "VND/month": "đ/tháng · chào thuê", "USD/m2/month": "USD/m²/tháng · chào thuê" };
    const end = row.upper_price && row.upper_price !== row.price ? " – " + format(row.upper_price) : "";
    return format(row.price) + end + " " + (unit[row.unit] || row.unit);
  }
  function describe(row) {
    const el = element("div", "");
    el.append(element("strong", label(row)));
    const kind = row.group === "additional" ? "Mốc đề xuất" :
      row.group === "refinement" ? "Đề xuất thay mốc cũ" :
      row.category === "company" ? "Tên công ty hoặc chi nhánh" :
      row.category === "business_service" ? "Điểm kinh doanh, dịch vụ" : "";
    for (const value of [
      [kind, row.subtype.replaceAll("_", " ")].filter(Boolean).join(" · "),
      row.name && row.address, row.ward ? row.ward_name : "Chưa định vị theo địa giới 2025", price(row),
      row.area ? format(row.area) + " m²" : "",
      row.verified ? "Đã duyệt trong danh bạ gốc" : "Chưa xác minh" + (row.score != null ? " · Điểm " + format(row.score) : ""),
      row.shift_m!=null && "Mốc cũ "+row.previous_method+" · dịch chuyển "+format(row.shift_m)+" m. Khoảng dịch chuyển không đo sai số thực tế.",
      row.reference_name && "Tên tại điểm tham khảo · " + row.reference_name,
      row.reference_address && "Địa chỉ nguồn · " + row.reference_address,
      row.group && row.group !== "base" && "Mã đối chiếu · " + row.source_id,
      [row.source,row.observed].filter(Boolean).join(" · "), row.license, row.id
    ]) if (value) el.append(element("p", value));
    return el;
  }
  async function get(path, signal) {
    const res = await fetch("/api/v1/expansion" + path, {signal, cache: "no-store"});
    if (!res.ok) throw Error("Không tải được dữ liệu thị trường.");
    return res.json();
  }
  // Nguồn và năm lấy từ chính lớp đang xem, mỗi ô đếm theo lựa chọn của ô kia. Chỉ có một nguồn hoặc một
  // năm thì ghi ra, không cho chọn.
  let facetLayer, facetKey;
  function fill(name, all, rows, chosen) {
    const select = input(name), only = rows.length === 1 && !chosen;
    select.replaceChildren(new Option(only ? "Chỉ có: " + rows[0].label : all, ""));
    select.disabled = only || !rows.length;
    if (select.disabled) return;
    for (const r of rows) select.add(new Option(r.label + " (" + format(r.count) + ")", r.key));
    if (rows.some(r => r.key === chosen)) select.value = chosen;
  }
  async function syncFacets(source = "", year = "") {
    const layer = input("layer").value;
    const query = new URLSearchParams({layer, source: source || "", year: year || ""}), key = query.toString();
    if (layer !== facetLayer) for (const [name, all] of [["source","Tất cả nguồn"],["year","Mọi năm"]]) fill(name, all, []);
    facetLayer = layer;
    facetKey = key;
    try {
      const data = await get("/facets?" + query);
      if (key !== facetKey) return;
      fill("source", "Tất cả nguồn", data.sources, source);
      fill("year", "Mọi năm", data.years, year);
    } catch {
      if (key === facetKey) facetLayer = facetKey = null;  // lần tìm sau thử lại
    }
  }
  function params() {
    const layer = input("layer").value, source = input("source").value, year = input("year").value;
    if (layer !== facetLayer) syncFacets();
    else if (new URLSearchParams({layer, source, year}).toString() !== facetKey) syncFacets(source, year);
    const p = new URLSearchParams(new FormData(form));
    if (p.get("layer") === "economy") { p.delete("ward"); p.delete("min_score"); }
    return p;
  }
  function bind(data, map) {
    const url = new URLSearchParams(location.search);
    const layers = [...(data.outlets?.views || []), ...data.layers, ...(data.coverage?.views || [])].filter(l => !map || l.points > 0);
    input("layer").replaceChildren(...layers.map(l => new Option(l.label, l.key)));
    if (layers.some(l => l.key === "business")) input("layer").value = "business";
    for (const [code, name] of data.wards) input("ward").add(new Option(name, code));
    for (const key of ["layer","ward","batch","min_score"]) {
      if (key === "min_score" && /^(?:0\.\d{1,3}|1(?:\.0{1,3})?)$/.test(url.get(key)) &&
          !Array.from(input(key).options).some(o => o.value === url.get(key))) {
        input(key).add(new Option("Từ " + Number(url.get(key)).toLocaleString("vi-VN"),url.get(key)));
      }
      if (Array.from(input(key).options).some(o => o.value === url.get(key))) input(key).value = url.get(key);
    }
    input("q").value = (url.get("q") || "").slice(0,100);
    return syncFacets(url.get("source"), url.get("year"));
  }
  return {get, params, bind, syncFacets, form, input, element, format, describe, price, label};
})();
