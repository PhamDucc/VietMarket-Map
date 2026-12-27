"use strict";
(() => {
  const root = document.getElementById("coffee-root");
  if (!root) return;

  const DEFAULT_WARD = "00166";
  const byId = (id) => document.getElementById(id);

  const statusEl = byId("coffee-status");
  const retryBtn = byId("coffee-retry");
  const ledgerEl = byId("coffee-ledger");
  const wardSelect = byId("coffee-ward");
  const searchInput = byId("coffee-search");
  const maxInput = byId("coffee-max");
  const resetBtn = byId("coffee-reset");
  const tableCountEl = byId("coffee-table-count");
  const wardRowsEl = byId("coffee-ward-rows");
  const detailHeadingEl = byId("coffee-detail-heading");
  const detailMetaEl = byId("coffee-detail-meta");
  const checkEl = byId("coffee-check");
  const detailStatusEl = byId("coffee-detail-status");
  const gapBoxEl = byId("coffee-gap-box");
  const gapEl = byId("coffee-gap");
  const segmentsEl = byId("coffee-segments");
  const pricesEl = byId("coffee-prices");
  const sourcesEl = byId("coffee-sources");

  const demandSection = document.getElementById("demand");
  const demandTrigger = document.querySelector('[data-tab="demand"]');

  let loaded = false;
  let loading = false;
  let wards = [];
  let wardMap = new Map();
  let selectedCode = "";
  let detailController = null;
  let observer = null;

  function el(tag, text, cls) {
    const node = document.createElement(tag);
    if (text != null && text !== "") node.textContent = String(text);
    if (cls) node.className = cls;
    return node;
  }

  function fold(value) {
    return String(value || "")
      .normalize("NFKC")
      .toLowerCase()
      .replace(/đ/g, "d")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .replace(/\s+/g, " ")
      .trim();
  }

  function fmtNum(value) {
    if (value == null || value === "") return "—";
    const n = Number(value);
    return Number.isFinite(n) ? n.toLocaleString("vi-VN") : "—";
  }

  function fmtVnd(value) {
    if (value == null || value === "") return "—";
    const n = Number(value);
    return Number.isFinite(n) ? n.toLocaleString("vi-VN") + " đ" : "—";
  }

  function fmtDelta(after, before) {
    const a = Number(after);
    const b = Number(before);
    if (!Number.isFinite(a) || !Number.isFinite(b)) return "—";
    const diff = a - b;
    if (diff > 0) return "+" + diff.toLocaleString("vi-VN");
    return diff.toLocaleString("vi-VN");
  }

  function isSafeHttpUrl(url) {
    return typeof url === "string" && /^https?:\/\//i.test(url.trim());
  }

  function setStatus(target, message, isError) {
    target.textContent = message;
    target.classList.toggle("coffee-status-error", Boolean(isError));
  }

  function renderLedger(summary) {
    const s = summary || {};
    const tiles = [
      ["Điểm cà phê sau gộp", fmtNum(s.total)],
      ["Bản ghi đã gộp trùng", fmtNum(s.merged)],
      ["Cần đối chiếu thêm", fmtNum(s.uncertain)],
      ["Xã, phường có điểm", fmtNum(s.covered)],
    ];
    ledgerEl.replaceChildren(
      ...tiles.map(([label, value]) => {
        const box = el("div", "", "coffee-tile");
        box.append(el("dt", label), el("dd", value));
        return box;
      })
    );
  }

  function renderSources(sources) {
    const list = Array.isArray(sources) ? sources : [];
    if (!list.length) {
      sourcesEl.replaceChildren(el("li", "Chưa có danh mục nguồn bổ sung từ máy chủ.", "coffee-empty-inline"));
      return;
    }
    sourcesEl.replaceChildren(
      ...list.map((src) => {
        const li = el("li", "", "coffee-source-item");
        const title = src?.title || src?.url || "Nguồn tham khảo";
        if (isSafeHttpUrl(src?.url)) {
          const link = el("a", title, "coffee-source-link");
          link.href = src.url.trim();
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          li.append(link);
        } else {
          li.append(el("strong", title));
        }
        if (src?.note) {
          li.append(el("span", " — " + src.note, "coffee-source-note"));
        }
        return li;
      })
    );
  }

  function populateSelect(list) {
    const options = list.map((w) => {
      const text = w.name + " (" + w.code + ") · " + fmtNum(w.count) + " quán";
      return new Option(text, w.code);
    });
    wardSelect.replaceChildren(...options);
    wardSelect.disabled = !list.length;
  }

  function filteredWards() {
    const q = fold(searchInput.value);
    const rawMax = maxInput.value.trim();
    const hasMax = rawMax !== "";
    const maxVal = hasMax ? Number(rawMax) : null;
    const validMax = hasMax && Number.isFinite(maxVal) && maxVal >= 0;

    resetBtn.hidden = !q && !hasMax;

    return wards.filter((w) => {
      if (q && !w._folded.includes(q) && !String(w.code).includes(q)) return false;
      if (validMax) {
        const count = w.count == null ? NaN : Number(w.count);
        if (!Number.isFinite(count) || count > maxVal) return false;
      }
      return true;
    });
  }

  function renderWardTable() {
    const list = filteredWards();
    tableCountEl.textContent =
      "Hiển thị " + fmtNum(list.length) + " / " + fmtNum(wards.length) + " xã, phường";

    if (!list.length) {
      const tr = document.createElement("tr");
      const td = el("td", "Không có xã, phường nào khớp điều kiện lọc hiện tại.", "coffee-empty-cell");
      td.colSpan = 7;
      tr.append(td);
      wardRowsEl.replaceChildren(tr);
      return;
    }

    const fragment = document.createDocumentFragment();
    for (const w of list) {
      const tr = document.createElement("tr");
      const active = w.code === selectedCode;
      if (active) tr.className = "coffee-row-active";

      const rankCell = el("td", w.rank ? fmtNum(w.rank) : "—", "coffee-num");

      const nameCell = document.createElement("td");
      const btn = el("button", w.name, "btn coffee-ward-btn");
      btn.type = "button";
      btn.setAttribute("aria-pressed", active ? "true" : "false");
      btn.title = "Xem phân tích chi tiết cho " + w.name + " (" + w.code + ")";
      btn.onclick = () => selectWard(w.code, true);
      nameCell.append(btn, el("span", w.code, "coffee-code"));

      const osmCell = el("td", fmtNum(w.osm), "coffee-num");
      const rawCell = el("td", fmtNum(w.raw), "coffee-num");
      const countCell = el("td", fmtNum(w.count), "coffee-num coffee-strong");

      const diff = Number(w.count) - Number(w.osm);
      const deltaClass =
        "coffee-num " +
        (Number.isFinite(diff) && diff > 0 ? "coffee-delta-up" : Number.isFinite(diff) && diff < 0 ? "coffee-delta-down" : "");
      const deltaCell = el("td", fmtDelta(w.count, w.osm), deltaClass.trim());
      const uncertainCell = el("td", fmtNum(w.uncertain), "coffee-num");

      tr.append(rankCell, nameCell, osmCell, rawCell, countCell, deltaCell, uncertainCell);
      fragment.append(tr);
    }
    wardRowsEl.replaceChildren(fragment);
  }

  function renderSegments(segments) {
    const list = Array.isArray(segments) ? segments : [];
    if (!list.length) {
      segmentsEl.replaceChildren(
        el("p", "Chưa có đủ tín hiệu phân khúc giả thuyết cho địa bàn này.", "coffee-empty")
      );
      return;
    }

    const fragment = document.createDocumentFragment();
    for (const seg of list) {
      const card = el("div", "", "coffee-seg-card");
      const top = el("div", "", "coffee-seg-top");
      top.append(el("h5", seg?.label || "Phân khúc giả thuyết"));
      if (seg?.signal) {
        top.append(el("span", seg.signal, "coffee-signal"));
      }
      card.append(top);

      const dl = el("dl", "", "coffee-seg-dl");
      const fields = [
        ["Need (nhu cầu cốt lõi)", seg?.need],
        ["Want (mong muốn)", seg?.want],
        ["Gợi ý hành động / kiểm chứng", seg?.action],
      ];
      for (const [label, value] of fields) {
        if (!value) continue;
        const row = el("div", "", "coffee-seg-row");
        row.append(el("dt", label), el("dd", value));
        dl.append(row);
      }
      card.append(dl);
      fragment.append(card);
    }
    segmentsEl.replaceChildren(fragment);
  }

  function renderPrices(prices) {
    const list = Array.isArray(prices) ? prices : [];
    if (!list.length) {
      const tr = document.createElement("tr");
      const td = el("td", "Chưa có dữ liệu giá niêm yết cho địa bàn này.", "coffee-empty-cell");
      td.colSpan = 4;
      tr.append(td);
      pricesEl.replaceChildren(tr);
      return;
    }

    const fragment = document.createDocumentFragment();
    for (const item of list) {
      const tr = document.createElement("tr");
      tr.append(
        el("td", (item?.name || "Nhóm đồ uống") + " · " + item.below + "/" + item.sample + " giá dưới 35.000 đ"),
        el("td", fmtVnd(item?.min), "coffee-num"),
        el("td", fmtVnd(item?.median), "coffee-num coffee-strong"),
        el("td", fmtVnd(item?.max), "coffee-num")
      );
      fragment.append(tr);
    }
    pricesEl.replaceChildren(fragment);
  }

  function renderCheck(check) {
    const osm = check?.osm;
    const named = (osm?.total || 0) - (osm?.unnamed || 0);
    checkEl.textContent = !check
      ? "Đối chiếu nguồn: chưa có dữ liệu."
      : "Đối chiếu nguồn: " + fmtNum(osm?.second || 0) + "/" + fmtNum(named) +
        " quán OSM có tên được nguồn khác ghi cùng tên trong 80 m. Chưa xác minh tại chỗ.";
  }

  async function selectWard(code, scrollToDetail) {
    if (!code) return;
    selectedCode = code;
    if (wardSelect.value !== code && wardMap.has(code)) {
      wardSelect.value = code;
    }
    renderWardTable();

    const w = wardMap.get(code);
    if (w) {
      detailHeadingEl.textContent = w.name + " (" + w.code + ")";
      detailMetaEl.textContent =
        "Hạng " +
        (w.rank ? fmtNum(w.rank) : "—") +
        " · OSM gốc: " +
        fmtNum(w.osm) +
        " · Nguồn bổ sung " +
        fmtNum(w.raw) +
        " · Sau gộp: " +
        fmtNum(w.count) +
        " · Cần đối chiếu: " +
        fmtNum(w.uncertain);
    } else {
      detailHeadingEl.textContent = "Địa bàn " + code;
      detailMetaEl.textContent = "";
    }

    byId("coffee-map").href = mapLink("", { ward: code }).href;
    byId("coffee-map").hidden = false;

    detailController?.abort();
    detailController = new AbortController();
    const signal = detailController.signal;

    setStatus(detailStatusEl, "Đang tải phân khúc giả thuyết và giá niêm yết…", false);
    window.customerResearch?.select(null);
    gapBoxEl.hidden = true;
    gapEl.textContent = "";
    checkEl.textContent = "";
    segmentsEl.replaceChildren();
    pricesEl.replaceChildren();

    if (scrollToDetail) {
      byId("coffee-detail")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
    }

    try {
      const res = await fetch("/api/v1/coffee/" + encodeURIComponent(code), {
        signal,
        cache: "no-store",
      });
      if (!res.ok) throw new Error("HTTP " + res.status);
      const data = await res.json();
      if (signal.aborted) return;

      if (data?.gap) {
        gapEl.textContent = data.gap;
        gapBoxEl.hidden = false;
      }
      window.customerResearch?.select(data,code);
      renderCheck(data?.check);
      renderSegments(data?.segments);
      renderPrices(data?.prices);
      setStatus(
        detailStatusEl,
        "Đã tải phân tích giả thuyết theo tín hiệu và bảng giá niêm yết (VND).",
        false
      );
    } catch (err) {
      if (signal.aborted) return;
      setStatus(
        detailStatusEl,
        "Không tải được chi tiết địa bàn. Chọn lại xã, phường hoặc thử lại sau.",
        true
      );
      renderSegments([]);
      renderPrices([]);
    }
  }

  async function loadOverview() {
    if (loading || loaded) return;
    loading = true;
    retryBtn.hidden = true;
    setStatus(statusEl, "Đang tải dữ liệu cà phê theo xã, phường…", false);

    try {
      const res = await fetch("/api/v1/coffee", { cache: "no-store" });
      if (!res.ok) throw new Error("HTTP " + res.status);
      const data = await res.json();

      const rawWards = Array.isArray(data?.wards) ? data.wards : [];
      wards = rawWards
        .map((w) => ({
          ...w,
          code: String(w.code ?? ""),
          name: String(w.name ?? w.code ?? ""),
          _folded: fold(w.name),
        }))
        .sort((a, b) => {
          const ra = a.rank || Number.MAX_SAFE_INTEGER;
          const rb = b.rank || Number.MAX_SAFE_INTEGER;
          return ra - rb || a.name.localeCompare(b.name, "vi");
        });
      wardMap = new Map(wards.map((w) => [w.code, w]));

      window.customerResearch?.overview(data.research,data.summary,data.wards);
      renderLedger(data?.summary);
      const stable = document.getElementById("cg-stability");
      if (stable && data.stability && data.comparison?.always?.length) stable.textContent = "Toàn Hà Nội · Luôn trong top 5 qua " + data.comparison.scenarios + " kịch bản trọng số ±20% trên " + data.stability.eligible + " địa bàn đủ dữ liệu gồm " + data.comparison.always.join(", ") + ".";
      renderSources(data?.sources);
      populateSelect(wards);

      loaded = true;
      if (observer) {
        observer.disconnect();
        observer = null;
      }

      if (!wards.length) {
        renderWardTable();
        setStatus(statusEl, "Chưa có dữ liệu quán cà phê theo xã, phường.", false);
        setStatus(detailStatusEl, "Chưa có địa bàn để phân tích.", false);
        return;
      }

      setStatus(
        statusEl,
        "Đã tải " + fmtNum(wards.length) + " xã, phường. Dữ liệu chỉ phục vụ sàng lọc tham khảo.",
        false
      );
<<<<<<< HEAD
      const linked = LINK.wards.find((code) => wardMap.has(code));  // LINK: phường mở từ bản đồ, xem studio.js
      const initialCode = linked || (wardMap.has(DEFAULT_WARD) ? DEFAULT_WARD : wards[0].code);
      selectWard(initialCode, Boolean(linked));
=======
      const linked=byId("ward")?.value || new URLSearchParams(location.search).get("ward");
      const initialCode = wardMap.has(linked)?linked:wardMap.has(DEFAULT_WARD) ? DEFAULT_WARD : wards[0].code;
      selectWard(initialCode, false);
>>>>>>> origin/main
    } catch (err) {
      retryBtn.hidden = false;
      setStatus(
        statusEl,
        "Không tải được dữ liệu cà phê (/api/v1/coffee). Kiểm tra dữ liệu trên máy chủ rồi thử lại.",
        true
      );
    } finally {
      loading = false;
    }
  }

  function isDemandVisible() {
    if (demandSection) return !demandSection.hidden;
    return demandTrigger?.getAttribute("aria-pressed") === "true" || location.hash === "#demand";
  }

  function ensureLoaded() {
    if (!loaded && !loading) loadOverview();
  }

  wardSelect.addEventListener("change", () => {
    if (wardSelect.value) {
      selectWard(wardSelect.value, false);
      const other=byId("ward");
      if(other?.options.length && other.value!==wardSelect.value){other.value=wardSelect.value;other.dispatchEvent(new Event("change"));}
    }
  });
  searchInput.addEventListener("input", renderWardTable);
  maxInput.addEventListener("input", renderWardTable);
  resetBtn.addEventListener("click", () => {
    searchInput.value = "";
    maxInput.value = "";
    renderWardTable();
  });
  retryBtn.addEventListener("click", () => {
    loaded = false;
    loadOverview();
  });

  if (demandTrigger) {
    demandTrigger.addEventListener("click", ensureLoaded);
  }
  if (demandSection && typeof MutationObserver !== "undefined") {
    observer = new MutationObserver(() => {
      if (!demandSection.hidden) ensureLoaded();
    });
    observer.observe(demandSection, { attributes: true, attributeFilter: ["hidden"] });
  }
  if (isDemandVisible()) {
    ensureLoaded();
  }
})();
