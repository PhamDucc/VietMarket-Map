"use strict";
(() => {
  const {get, params, bind, form, input, element, format, describe, price, label} = window.marketCatalogue;
  const byId = id => document.getElementById(id);
  const status = byId("market-status"), prev = byId("market-prev"), next = byId("market-next");
  const results = byId("market-results"), page = byId("market-page");
  const trigger = document.querySelector('[data-tab="expansion"]');
  const limit = 25;
  const engine = document.querySelector(".studio").dataset.mapMode === "offline" ? "offline" : "local";
  let loading = false, ready = false, offset = 0, active;
  function coverage(c, tile) {
    if (!c) return;
    byId("coverage-card").hidden = false;
    const percent = (100 * c.display / c.active).toLocaleString("vi-VN", {maximumFractionDigits: 2});
    byId("coverage-ledger").replaceChildren(tile("Hồ sơ danh bạ", c.active),
      tile("Đã có mốc", c.previous), tile("Mốc đề xuất mới", c.new), tile("Hiển thị chung", c.display));
    byId("coverage-note").textContent = percent + "% hồ sơ có mốc khi bật đề xuất. " +
      format(c.verified) + " hồ sơ đã duyệt. Các mốc mới chưa xác minh. " + format(c.upgrades) +
      " đề xuất thay mốc cũ được tính riêng. Dữ liệu chụp tại thời điểm đối chiếu.";
    if (c.sync?.updated_at) {
      const time = new Date(c.sync.updated_at);
      if (!isNaN(time.getTime())) byId("coverage-note").append(element("span", " Lần đồng bộ PostGIS gần nhất lúc " + time.toLocaleString("vi-VN") + "."));
    }
    if (c.active && c.verified != null) {
      const quality = byId("company-quality");
      quality.replaceChildren(element("h4","Độ phủ hồ sơ doanh nghiệp"));
      for (const [title,value] of [["Tọa độ đã duyệt",c.verified],["Mốc cũ chưa duyệt",c.previous-c.verified],
        ["Mốc đề xuất mới",c.new],["Chưa định vị",c.active-c.display]]) {
        const row = element("div","");
        row.className = "cr-row";
        const meter = document.createElement("meter");
        meter.max = c.active;
        meter.value = value;
        meter.setAttribute("aria-label",title);
        row.append(element("span",title),meter,element("strong",format(value)));
        quality.append(row);
      }
      quality.append(element("p", (100*c.display/c.active).toLocaleString("vi-VN",{maximumFractionDigits:2})+
        "% hồ sơ có mốc hiển thị. Chỉ "+format(c.verified)+" hồ sơ đã duyệt tọa độ. Các mốc khác dùng để xem phân bố, không dùng để dẫn đường đến số nhà."));
    }
    if (c.quality) {
      const q=c.quality;
      byId("company-quality").append(
        element("p",format(q.records)+" hồ sơ dùng chung "+format(q.positions)+" vị trí. Trong số đó, "+
        format(q.approved)+" hồ sơ đã duyệt nằm tại "+format(q.approved_positions)+" vị trí."),
        element("p","Đã duyệt hoặc khớp địa chỉ · "+format(q.numbered)+" hồ sơ tại "+format(q.numbered_positions)+
        " vị trí. Khớp địa chỉ chưa xác nhận doanh nghiệp hoạt động tại đó."),
        element("p","Kiểm tra ranh giới · "+format(q.records-q.unchecked-q.outside)+" hồ sơ trong hoặc trên ranh giới xã/phường đã gán · "+
        format(q.outside)+" ngoài ranh giới · "+format(q.unchecked)+" chưa kiểm tra. Đây là phép kiểm tra hình học, không xác minh số nhà.","cr-note"));
    }
    if(c.partition && c.before && c.improved!=null){
      const details=element("details","");
      details.append(element("summary","Kiểm tra độ phủ và mốc được thay thế"));
      const p=c.partition,m=c.methods;
      details.append(element("p","Đợt đối chiếu bổ sung thêm "+format(p.mapped-c.before.mapped)+" hồ sơ. "+
        format(c.improved)+" hồ sơ cũ được ưu tiên mốc khớp địa chỉ trong bán kính 100 m, vẫn chưa duyệt. "+
        "Mốc dịch chuyển không chứng minh khoảng cách đến trụ sở thật."),
        element("p","Còn "+format(p.searchable)+" hồ sơ có địa chỉ chưa gắn mốc, "+format(p.missing)+
        " thiếu địa chỉ, "+format(p.review)+" cần duyệt và "+format(p.repeat)+" bản ghi lặp."),
        element("p","Mốc ngõ, đoạn đường chính, cụm địa chỉ, dự án và thôn xóm chỉ dùng xem phân bố. Một số mốc dùng vị trí của địa điểm tham chiếu khác, không dùng để dẫn đường."));
      byId("company-quality").append(details);
    }
    if (c.methods) {
      const counts = c.methods;
      byId("coverage-note").append(" Trong số mốc mới có " + format(counts.bracket || 0) +
        " nội suy cùng bên, " + format(counts.corridor || 0) + " mốc đoạn đường và " +
        format(counts.village || 0) + " mốc thôn/làng, "+format(counts.junction||0)+" giao điểm ngõ và "+
        format(counts.nearby||0)+" số nhà lân cận. Các mốc này không xác định số nhà của doanh nghiệp. "+
        format(counts.unit||0)+" địa chỉ sau chuẩn hóa và "+format(counts.shared||0)+" mốc dùng chung địa chỉ chưa được duyệt.");
    }
    const show = (key, ward = "") => {
      form.reset();
      input("layer").value = key;
      input("ward").value = ward;
      input("q").value = "";
      search();
      form.scrollIntoView({block:"nearest"});
    };
    const choose = (label, key, ward) => {
      const b = element("button",label,"btn small");
      b.type = "button";
      b.onclick = () => show(key,ward);
      return b;
    };
    byId("coverage-actions").replaceChildren(choose("Xem mốc mới","additional"),
      choose("Đối chiếu mốc cũ","refinement"), choose("Xem chung","coverage"));
    if (c.improved) byId("coverage-actions").append(choose("Đã nâng cấp","improved"));
    if (c.quality) byId("coverage-actions").append(choose("Đã duyệt hoặc khớp địa chỉ","numbered"));
    if (c.views.some(v=>v.key==="approved")) byId("coverage-actions").append(choose("Đã duyệt","approved"));
    if (c.views.some(v=>v.key==="proximity")) byId("coverage-actions").append(choose("Mốc gần đúng","proximity"));
    if (c.review) {
      const a = c.review.actions;
      if (a.proposed) byId("coverage-actions").append(choose("OSM và Overture","consensus"));
      byId("coverage-note").append(element("span", " Đã xét " + format(c.review.total) +
        " hồ sơ chờ, gồm " + format(a.repeat || 0) + " bản ghi lặp, " + format(a.proposed || 0) +
        " mốc đã tính trong tổng mới và " + format(a.review || 0) + " hồ sơ cần kiểm tra."));
    }
    const body = byId("coverage-wards").querySelector("tbody");
    body.replaceChildren();
    for (const w of [...c.wards].sort((a,b) => b.added - a.added || b.before - a.before)) {
      const tr = body.insertRow();
      tr.insertCell().append(choose(w.name, "coverage", w.code));
      tr.insertCell().textContent = format(w.before);
      tr.insertCell().textContent = "+" + format(w.added);
      tr.insertCell().textContent = format(w.before+w.added);
      const row=c.quality?.wards[w.code];
      for(const key of ["positions","numbered","approved"]) tr.insertCell().textContent=row?format(row[key]):"—";
    }
  }
  function fillSummary(data) {
    const tile = (name, value) => {
      const node = element("div", "", "tile");
      node.append(element("dt", name), element("dd", format(value)));
      return node;
    };
    byId("market-summary").replaceChildren(
      tile("Tổng bản ghi bổ sung", data.total), tile("Có tọa độ", data.points),
      tile("Xã, phường", data.wards.length), tile("Lớp dữ liệu", data.layers.length)
    );
    const count = key => format(data.batches.reduce((n,b) => n + (b[key] || 0), 0));
    coverage(data.coverage,tile);
    const o = data.outlets;
    if (data.outlet_error) {
      byId("outlet-board").hidden = false;
      byId("outlet-board").replaceChildren(element("p","Không đọc được gói điểm kinh doanh. Kiểm tra outlets.sqlite trên máy chủ."));
    }
    if (o) {
      byId("outlet-board").hidden = false;
      byId("outlet-ledger").replaceChildren(tile("Đầu vào",o.inputs),tile("Dòng lặp",o.merged),tile("Sau gộp",o.total),tile("Vị trí",o.positions));
      byId("outlet-note").textContent = "Bản chụp gồm danh bạ, dịch vụ, bán lẻ và ăn uống. Nhiều cơ sở có thể chung địa chỉ. Không cộng các lớp gốc vào tổng. " + format(o.candidates) + " gợi ý cho danh bạ đang chờ kiểm tra.";
      const pick = byId("outlet-sector");
      const render = () => {
        const k = pick.value;
        const rows = [...o.wards].sort((a,b)=>b[k]-a[k] || a.name.localeCompare(b.name,"vi"));
        byId("outlet-top").textContent = format(o.sectors[k] || 0) + " điểm · " + rows.filter(w=>w[k]).slice(0,3).map(w=>w.name+" ("+format(w[k])+")").join(", ");
        byId("outlet-rows").replaceChildren(...rows.map(w=>{
          const tr=document.createElement("tr");
          tr.insertCell().textContent=w[k+"_rank"] || "—";
          const a=element("a",w.name);
          a.href="/?map="+engine+"&companies=off&layer=outlet_"+k+"&ward="+encodeURIComponent(w.code);
          tr.insertCell().append(a);
          for (const n of [w.food,w.retail,w.business,w.food+w.retail+w.business]) tr.insertCell().textContent=format(n);
          return tr;
        }));
      };
      pick.onchange=render;
      render();
    }
    const audit = data.alleys;
    if (data.alley_error) {
      byId("alley-title").textContent = "Chưa đọc được bảng đối chiếu ngõ. Kiểm tra gói dữ liệu trên máy chủ.";
      byId("alley-card").hidden = false;
    }
    if (audit?.rows?.length && audit.rows.every(r => r && Array.isArray(r.named) && Array.isArray(r.tagged))) {
      byId("alley-title").textContent = "Đối chiếu " + audit.rows.length + " địa bàn thiếu tên ngõ trong ma trận";
      byId("alley-source").textContent = audit.source + ". Đếm đoạn đường cắt địa bàn, có thể trùng giữa các xã. Đường dân cư chưa có tên chưa chắc là ngõ. Dấu — nghĩa là chưa đối chiếu.";
      byId("alley-rows").replaceChildren(...audit.rows.map(r => {
        const row = document.createElement("tr");
        const extra = r.crosscheck;
        const second = extra?.named && extra.tagged ? extra.named.length + " / " + extra.tagged.length : "—";
        for (const v of [r.name, format(r.ways), format(r.unnamed_local), format(r.named.length), format(r.tagged.length), second])
          row.append(element("td",v));
        return row;
      }));
      byId("alley-card").hidden = false;
    }
    byId("coverage-error").hidden = !data.coverage_error;
    byId("market-quality").textContent =
      "Đã tách riêng " + count("NEW_LAYER") + " bản ghi thuộc lớp khác, " + count("ENRICHMENT") +
      " bản ghi bổ sung thông tin, " + count("POSSIBLE_DUPLICATE") + " trường hợp nghi trùng và " +
      count("REJECTED") + " bản ghi bị loại.";
    const sites = new Set(data.reviews.map(r => r.site_id));
    byId("market-review-label").textContent = data.reviews.length + " đề xuất cho " + sites.size + " hồ sơ chờ duyệt";
    const review = byId("market-review");
    review.replaceChildren(...data.reviews.map(r => element("p", "Đợt " + r.batch + " · " + r.site_id +
      (r.warning ? " · Cảnh báo lệch địa bàn" : " · Cần đối chiếu"), r.warning ? "error" : "note")));
    byId("market-sources").replaceChildren(...data.sources.map(([name,license]) => element("li", name + " · " + license)));
  }
  function display(data) {
    const table = element("table", "");
    const header = table.createTHead().insertRow();
    for (const h of ["Bản ghi và nguồn", "Địa bàn", "Phân loại / giá", "Tin cậy", "Vị trí"]) header.append(element("th",h));
    const body = table.createTBody();
    for (const r of data.items) {
      const tr = body.insertRow();
      const detail = element("details","");
      detail.append(element("summary",label(r)), describe(r));
      tr.insertCell().append(detail, element("small", r.source + (r.batch ? " · Đợt " + r.batch : "")));
      tr.insertCell().textContent = r.ward ? r.ward_name : "Chưa định vị";
      const category = r.layer === "business" ? (r.category === "company" ? "Công ty / chi nhánh" : "Điểm dịch vụ") :
        r.subtype.replaceAll("_"," ");
      tr.insertCell().textContent = price(r) || category;
      tr.insertCell().textContent = r.score == null ? "—" : format(r.score);
      const cell = tr.insertCell();
      if (r.lon == null) cell.textContent = "—";
      else {
        const link = element("a","Xem bản đồ","btn small");
        // The internal view never starts an SDK session on navigation.
        link.href = "/?" + new URLSearchParams({map:engine,companies:"off",layer:r.layer,market_id:r.id});
        cell.append(link);
      }
    }
    results.replaceChildren(...(data.total ? [table] : []));
    results.scrollTop = 0;
    status.textContent = format(data.total) + " kết quả · " + format(data.points) + " có tọa độ" +
      (data.layer === "improved" ? " · Nâng cấp theo địa chỉ, chưa duyệt" : data.layer === "approved" ? " · Đã duyệt tọa độ" :
       data.layer === "numbered" ? " · Gồm địa chỉ khớp chưa duyệt" :
       data.layer === "coverage" || data.layer.startsWith("outlet") ? " · Gồm các mốc tham khảo" : " · Chưa xác minh");
    page.textContent = data.total ? "Trang " + (1+offset/limit) + " / " + format(Math.ceil(data.total/limit)) : "";
    prev.disabled = !offset;
    next.disabled = !data.has_more;
  }
  async function search(start = 0) {
    if (!ready) return;
    active?.abort();
    active = new AbortController();
    const signal = active.signal;
    offset = start;
    input("ward").disabled = input("min_score").disabled = input("layer").value === "economy";
    const query = params();
    query.set("limit", limit);
    query.set("offset", offset);
    status.textContent = "Đang tra cứu…";
    page.textContent = "";
    results.replaceChildren();
    prev.disabled = next.disabled = true;
    try {
      const data = await get("?" + query, signal);
      if (!signal.aborted) display(data);
    } catch (e) {
      if (!signal.aborted) status.textContent = "Không thể tải kết quả. Bấm Tìm kiếm để thử lại.";
    }
  }
  async function load() {
    if (ready || loading) return;
    loading = true;
    status.textContent = "Đang tải các lớp dữ liệu…";
    try {
      const data = await get("/summary");
      if (!data.available) throw Error();
      await bind(data, false);
      fillSummary(data);
      ready = true;
      search();
    } catch {
      status.textContent = "Chưa có dữ liệu mở rộng. Kiểm tra gói dữ liệu trên máy chủ rồi bấm Tìm kiếm.";
    } finally { loading = false; }
  }
  form.onsubmit = e => { e.preventDefault(); if (ready) search(); else load(); };
  form.onchange = e => { if (e.target.tagName === "SELECT") search(); };
  prev.onclick = () => search(Math.max(0,offset-limit));
  next.onclick = () => search(offset+limit);
  trigger.addEventListener("click",load);
  if (location.hash === "#expansion") trigger.click();
})();
