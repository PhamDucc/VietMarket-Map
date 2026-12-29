"use strict";
window.installExpansion = (state,bboxOf) => {
  const local = state.local, sdk = state.map;
  if (!local && !sdk) return;
  const {get, params, bind, form, input, element, format, describe, label} = window.marketCatalogue;
  const byId = id => document.getElementById(id);
  const panel = byId("market-panel"), enabled = byId("market-enabled"), status = byId("market-status");
  const pins = byId("market-pins"), detail = byId("market-detail");
  const heat = byId("outlet-heat");
  const outlets = key => ["outlets","outlet_food","outlet_retail","outlet_business"].includes(key);
  if (heat) heat.onchange = () => schedule();
  const svg = document.querySelector("#local-map svg");
  if (local && !svg) return;
  const url = new URLSearchParams(location.search);
  let setup, timer, controller, focused = url.get("market_id"), start = false, revision = 0;
  const areasReady = new Promise(resolve => document.addEventListener("market-areas-ready", resolve, {once:true}));
  const show = items => {
    detail.lastElementChild.replaceChildren(...items.map(describe));
    detail.hidden = false;
  };
  detail.querySelector("button").onclick = () => { detail.hidden = true; };
  function zoom(r, single = false) {
    if (local) local.focusPoint(r.lon, r.lat, single);
    else sdk.easeTo({center:[r.lon,r.lat],zoom: single ? 16 : Math.min(sdk.getZoom()+2, 20)});
  }
  // Số lớn ghi gọn để cụm không phình ngang; số đầy đủ nằm trong chú thích của nút
  const short = n => n < 1000 ? format(n) : (n/1000).toLocaleString("vi-VN",{maximumFractionDigits: n < 10000 ? 1 : 0}) + "k";
  const closest = () => sdk ? sdk.getZoom() >= 19.9 : local.bounds()[2] - local.bounds()[0] < 0.001;
  function draw(data) {
    const area = pins.getBoundingClientRect(), transform = svg?.getScreenCTM();
    if (local && !transform) return;
    const origin = sdk?.getCanvas().getBoundingClientRect();
    const place = item => {
      const coords = [item.lon, item.lat];
      const pt = local ? new DOMPoint(...local.project(coords)).matrixTransform(transform) : sdk.project(coords);
      return {item, x: pt.x + (origin?.left || 0) - area.left, y: pt.y + (origin?.top || 0) - area.top};
    };
    // Máy chủ chia khung nhìn thành số ô cố định, màn hình nhỏ thì các cụm đè lên nhau: gộp tiếp theo pixel.
    // Phóng hết cỡ thì chỉ gộp các bản ghi trùng tọa độ, bấm vào là xem được từng bản ghi.
    const gap = closest() ? 1 : 42;
    const groups = window.mapClusters.group(data.clusters.concat(data.items).map(place), gap);
    const size = g => g.reduce((n, p) => n + (p.item.count || 1), 0);
    const same = g => g.every(p => !p.item.count && p.item.lon === g[0].item.lon && p.item.lat === g[0].item.lat);
    const fragment = document.createDocumentFragment();
    const density = heat?.checked && outlets(input("layer").value);
    const maxCount = Math.max(1, ...groups.map(size));
    for (const g of groups) {
      const count = size(g), items = g.map(p => p.item), listed = same(g) || (closest() && !items[0].count);
      const mean = key => g.reduce((sum, p) => sum + (p[key] ?? p.item[key]) * (p.item.count || 1), 0) / count;
      const name = listed ? label(items[0]) + (count > 1 ? " và " + format(count - 1) + " bản ghi cùng chỗ" : "")
        : format(count) + " bản ghi, phóng to";
      const button = element("button", count > 1 ? short(count) : "", count > 1 ? "market-count" : "market-dot");
      button.title = name;
      if (density) {
        button.classList.add("outlet-hot");
        button.style.setProperty("--spread", (10 + 26 * Math.sqrt(count/maxCount)) + "px");
      }
      button.setAttribute("aria-label", name);
      button.style.left = mean("x") + "px";
      button.style.top = mean("y") + "px";
      button.onclick = () => {
        if (listed) return show(items);
        if (closest()) {
          status.textContent = "Cụm quá dày. Thu hẹp bộ lọc hoặc mở Tra cứu trong Phân tích.";
          return;
        }
        zoom({lon: mean("lon"), lat: mean("lat")});
      };
      fragment.append(button);
    }
    pins.replaceChildren(fragment);
    const selected = data.items.find(r => r.id === focused);
    if (selected) { show([selected]); focused = null; }
  }
  function schedule() {
    clearTimeout(timer);
    controller?.abort();
    pins.replaceChildren();
    detail.hidden = true;
    byId("coverage-hint").hidden = true;
    if (heat) heat.parentElement.hidden = true;
    if (!enabled.checked || !start) return;
    const b = sdk?.getBounds();
    const box = local ? local.bounds() : [b.getWest(),b.getSouth(),b.getEast(),b.getNorth()];
    if (!box) return;
    const args = params();
    const group = args.get("layer");
    if (heat) heat.parentElement.hidden = !outlets(group);
    const coverage = ["coverage","additional","refinement","consensus","proximity","approved","numbered","improved"].includes(group);
    byId("coverage-hint").hidden = !coverage || group === "approved" ;
    byId("market-link").href = "/studio?" + args + "#expansion";
    args.set("bbox",box.join(","));
    status.textContent = "Đang tải điểm trong khung nhìn…";
    timer = setTimeout(async () => {
      controller = new AbortController();
      const signal = controller.signal;
      try {
        const data = await get("?" + args, signal);
        if (signal.aborted) return;
        draw(data);
        status.textContent = format(data.points) + " bản ghi trong khung nhìn" +
          (data.positions != null ? " · " + format(data.positions) + " vị trí" : "") +
          (data.clusters.length ? " · " + format(data.clusters.length) + " cụm" : "") +
          (coverage ? " · Tính theo mã hồ sơ." : ".");
      } catch (e) {
        if (!signal.aborted) status.textContent = "Không tải được điểm. Bấm Tìm kiếm để thử lại.";
      }
    }, 230);
  }
  function prepare() {
    setup ??= get("/summary").then(async data => {
      if (!data.available) throw Error();
      await bind(data, true);
      const c=data.coverage;
      if(c)byId("unified-count").textContent=format(c.display)+" / "+format(c.active)+" hồ sơ có mốc · "+format(c.positions)+" vị trí · "+format(c.verified)+" đã duyệt trên toàn thành phố.";
      start = true;
      status.textContent = "Bật lớp để tải dữ liệu trong khung nhìn.";
      return true;
    }).catch(() => {
      setup = null;
      status.textContent = "Chưa có dữ liệu mở rộng. Kiểm tra gói dữ liệu trên máy chủ.";
      return false;
    });
    return setup;
  }
  for(const b of panel.querySelectorAll("[data-directory]")) b.onclick=async()=>{
    if(!await prepare())return;
    form.reset();
    input("layer").value=b.dataset.directory;
    if(!input("layer").value){status.textContent="Thiếu lớp đã chọn.";return;}
    await refresh(true);
  };
  window.prepareMarket = prepare;
  window.defaultDirectory=async()=>{
    if(revision)return;
    const ok=await prepare();
    if(revision)return;
    // Máy chủ không có danh bạ (bản công khai): giữ nguyên bản đồ. Bật danh bạ cũ sẽ bỏ phường mở từ liên kết
    if(!ok || ![...input("layer").options].some(o=>o.value==="coverage"))return;
    input("layer").value="coverage";
    panel.open=true;
    await refresh(false);
  };
  const legacy=byId("company-layers");
  const hideMarket=()=>{++revision;if(enabled.checked){enabled.checked=false;enabled.dispatchEvent(new Event("change"));}};
  legacy?.addEventListener("click",e=>{if(e.target.closest("#company-city,#company-verified,#company-strong"))hideMarket();});
  legacy?.addEventListener("change",e=>{if(e.target.type==="checkbox" && e.target.checked)hideMarket();});
  function exclusive(){
    const overlay=byId("supply-points");
    if(overlay?.value){overlay.value="";overlay.dispatchEvent(new Event("change"));}
    if(legacy?.querySelector('input[type=checkbox]:checked,button[aria-pressed=true]'))byId("company-clear").click();
  }
  panel.addEventListener("toggle", () => { if (panel.open) prepare(); });
  enabled.onchange = async () => {
    const version = ++revision;
    if(enabled.checked) exclusive();
    if (enabled.checked && !await prepare()) return;
    if (version !== revision) return;
    schedule();
    if (!enabled.checked) status.textContent = "Đã tắt lớp.";
  };
  async function refresh(fit) {
    const version = ++revision;
    if (!await prepare()) return;
    if (fit) await areasReady;
    if (version !== revision) return;
    focused = null;
    exclusive();
    enabled.checked = true;
    const code = input("ward").value;
    document.dispatchEvent(new CustomEvent("research-ward",{detail:code}));
    if (fit) {
      const picker = byId("area-level");
      if (picker.value !== "xa_phuong" && picker.options.length) {
        picker.value = "xa_phuong";
        picker.dispatchEvent(new Event("change"));
      }
      if (local) local.fit(code);
      else {
        const features=state.areas?.features.filter(f=>!code || f.properties.geo_code===code);
        const bounds=features?.length && bboxOf({features});
        if(bounds)sdk.fitBounds([[bounds[0],bounds[1]],[bounds[2],bounds[3]]],{padding:36,duration:0});
      }
    }
    schedule();
  }
  form.onsubmit = e => { e.preventDefault(); refresh(true); };
  form.onchange = e => { if (e.target.tagName === "SELECT") refresh(e.target.name === "ward"); };
  if (local) svg.addEventListener("market-viewport", schedule);
  else {
    sdk.on("movestart", () => {
      clearTimeout(timer);
      controller?.abort();
      pins.replaceChildren();
    });
    sdk.on("moveend", schedule);
    sdk.on("resize", schedule);
  }
  const isView = outlets(url.get("layer")) || ["coverage","additional","refinement","consensus","proximity","approved","numbered","improved"].includes(url.get("layer"));
  if (url.has("market_id") || isView) document.addEventListener("market-areas-ready", async () => {
    if (revision) return;
    panel.open = true;
    if (!await prepare() || revision) return;
    if (isView && input("layer").value !== url.get("layer")) {
      status.textContent = outlets(url.get("layer")) ? "Chưa nạp dữ liệu điểm kinh doanh." : "Danh bạ công ty chỉ dùng nội bộ, không có trên máy chủ này.";
      return;
    }
    if (!focused) {
      exclusive();
      enabled.checked = true;
      if (isView && input("ward").value) return refresh(true);
      schedule();
      return;
    }
    try {
      const data = await get("?" + new URLSearchParams({layer:input("layer").value, record_id:focused}));
      if (revision) return;
      const r = data.items[0];
      if (r?.lon == null) throw Error();
      input("q").value = r.id;
      enabled.checked = true;
      zoom(r, true);
      schedule();
    } catch { if (!revision) status.textContent = "Không tìm thấy vị trí của bản ghi."; }
  }, {once:true});
};
