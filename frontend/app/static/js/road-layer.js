// Pure client-side road/alley viewport loader for both SVG and WeMap renderers.
// No vendor calls: reads only the local /api/v1/roads proxy endpoint.
(() => {
  "use strict";

  const MAX_SPAN_DEG = 0.13;
  const PAGE_LIMIT = 1500;
  const MAX_FEATURES = 6000;
  const DEBOUNCE_MS = 250;
  const MAIN_HIGHWAYS =
    "motorway,motorway_link,trunk,trunk_link,primary,primary_link,secondary,secondary_link,tertiary,tertiary_link";

  const nf = new Intl.NumberFormat("vi-VN");
  const fmt = (n) => nf.format(n);
  const emptyCollection = () => ({ type: "FeatureCollection", features: [] });

  let activeCleanup = null;

  function resolveApiBase() {
    const base = (window.APP_CONFIG && window.APP_CONFIG.apiBase) || "/api/v1";
    return String(base).replace(/\/$/, "") + "/roads";
  }

  function normalizeViewport(bbox) {
    if (!Array.isArray(bbox) || bbox.length !== 4) return null;
    const west = Number(bbox[0]);
    const south = Number(bbox[1]);
    const east = Number(bbox[2]);
    const north = Number(bbox[3]);
    if (
      !Number.isFinite(west) ||
      !Number.isFinite(south) ||
      !Number.isFinite(east) ||
      !Number.isFinite(north) ||
      west >= east ||
      south >= north
    ) {
      return null;
    }
    const key = [west, south, east, north].map((v) => v.toFixed(6)).join(",");
    return { west, south, east, north, key };
  }

  function isTooWide(vp) {
    return vp.east - vp.west > MAX_SPAN_DEG || vp.north - vp.south > MAX_SPAN_DEG;
  }

  function createRoadLayer(paint) {
    if (activeCleanup) {
      activeCleanup();
      activeCleanup = null;
    }

    const render = typeof paint === "function" ? paint : () => {};
    const apiBase = resolveApiBase();
    const enabledEl = document.getElementById("roads-enabled");
    const modeEl = document.getElementById("roads-mode");
    const queryEl = document.getElementById("roads-query");
    const statusEl = document.getElementById("roads-status");

    let viewport = null;
    let timer = null;
    let controller = null;
    let seq = 0;
    let lastKey = "";

    const isEnabled = () => Boolean(enabledEl && enabledEl.checked);
    const currentMode = () => {
      const value = modeEl ? String(modeEl.value || "all").trim() : "all";
      return value === "main" || value === "alley" ? value : "all";
    };
    const currentQuery = () => (queryEl ? String(queryEl.value || "").trim() : "");

    function setStatus(message) {
      if (statusEl) statusEl.textContent = message;
    }

    function cancelPending() {
      if (timer !== null) {
        clearTimeout(timer);
        timer = null;
      }
      seq += 1;
      if (controller) {
        controller.abort();
        controller = null;
      }
    }

    function clearLayer(message) {
      cancelPending();
      lastKey = "";
      render(emptyCollection());
      setStatus(message);
    }

    async function load(requestKey) {
      cancelPending();
      const token = seq;
      const vp = viewport;
      const mode = currentMode();
      const q = currentQuery();

      if (!isEnabled()) {
        clearLayer("Lớp đường và ngõ đang tắt.");
        return;
      }
      if (!vp) {
        clearLayer("Đang chờ khung nhìn bản đồ…");
        return;
      }
      if (isTooWide(vp)) {
        clearLayer("Phóng gần hơn để tải lớp đường/ngõ (khung nhìn tối đa 0,13° mỗi chiều).");
        return;
      }

      const activeController = new AbortController();
      controller = activeController;
      const { signal } = activeController;
      const features = [];
      let total = null;
      let lastHasMore = false;

      setStatus("Đang tải lớp đường/ngõ…");

      try {
        while (features.length < MAX_FEATURES) {
          const remaining = MAX_FEATURES - features.length;
          const params = new URLSearchParams({
            bbox: vp.key,
            hanoi_only: "true",
            limit: String(Math.min(PAGE_LIMIT, remaining)),
            offset: String(features.length),
          });
          if (q) params.set("q", q);
          if (mode === "main") params.set("highway", MAIN_HIGHWAYS);
          else if (mode === "alley") params.set("alley", "true");

          const res = await fetch(apiBase + "?" + params.toString(), {
            signal,
            cache: "no-store",
          });
          if (token !== seq || signal.aborted || !isEnabled()) return;

          if (!res.ok) {
            let detail = "";
            try {
              const errBody = await res.json();
              if (errBody && typeof errBody.detail === "string") detail = errBody.detail;
            } catch {
              // Ignore non-JSON error responses.
            }
            throw new Error(detail || "HTTP " + res.status);
          }

          const batch = await res.json();
          if (token !== seq || signal.aborted || !isEnabled()) return;

          if (!batch || !Array.isArray(batch.features)) {
            throw new Error("Dữ liệu phản hồi không hợp lệ");
          }
          if (Number.isFinite(batch.total)) total = batch.total;

          const chunk = batch.features.slice(0, MAX_FEATURES - features.length);
          features.push(...chunk);
          lastHasMore = Boolean(batch.has_more);

          if (!lastHasMore || batch.features.length === 0 || features.length >= MAX_FEATURES) {
            break;
          }
          setStatus("Đang tải lớp đường/ngõ (" + fmt(features.length) + ")…");
        }

        if (token !== seq || signal.aborted || !isEnabled()) return;

        controller = null;
        lastKey = requestKey;
        render({ type: "FeatureCollection", features });

        const truncated =
          (total !== null && features.length < total) ||
          (lastHasMore && features.length >= MAX_FEATURES);

        if (features.length === 0) {
          setStatus(
            q
              ? 'Không tìm thấy đường/ngõ khớp "' + q + '" trong khung nhìn.'
              : "Không có dữ liệu đường/ngõ trong khung nhìn này."
          );
        } else if (truncated) {
          setStatus(
            total !== null
              ? "Đang hiện " +
                  fmt(features.length) +
                  " / " +
                  fmt(total) +
                  " đoạn đường/ngõ (giới hạn 6.000 đoạn; phóng gần hơn hoặc lọc tên để xem đủ)."
              : "Đang hiện " +
                  fmt(features.length) +
                  " đoạn đường/ngõ (một phần bị cắt ở giới hạn 6.000 đoạn; phóng gần hơn hoặc lọc tên)."
          );
        } else {
          setStatus(
            total !== null
              ? "Đang hiện " + fmt(features.length) + " / " + fmt(total) + " đoạn đường/ngõ."
              : "Đang hiện " + fmt(features.length) + " đoạn đường/ngõ."
          );
        }
      } catch (err) {
        if (token !== seq || signal.aborted || (err && err.name === "AbortError")) return;
        controller = null;
        lastKey = "";
        render(emptyCollection());
        const reason = err && err.message ? err.message : "lỗi kết nối";
        setStatus("Không tải được lớp đường/ngõ (" + reason + ").");
      }
    }

    function schedule(delayMs, moving = false) {
      if (timer !== null) {
        clearTimeout(timer);
        timer = null;
      }
      if (!isEnabled()) {
        clearLayer("Lớp đường và ngõ đang tắt.");
        return;
      }
      if (!viewport) {
        clearLayer("Đang chờ khung nhìn bản đồ…");
        return;
      }
      if (isTooWide(viewport)) {
        clearLayer("Phóng gần hơn để tải lớp đường/ngõ (khung nhìn tối đa 0,13° mỗi chiều).");
        return;
      }
      const requestKey = [viewport.key, currentMode(), currentQuery()].join("|");
      if (requestKey === lastKey && !controller) return;
      // Invalidate in-flight pages immediately, including during the debounce interval.
      cancelPending();
      lastKey = "";
      if (!moving) render(emptyCollection());
      setStatus("Đang cập nhật khung nhìn…");

      if (delayMs > 0) {
        timer = setTimeout(() => {
          timer = null;
          load(requestKey);
        }, delayMs);
      } else {
        load(requestKey);
      }
    }

    const onToggle = () => schedule(0);
    const onModeChange = () => {
      if (isEnabled()) schedule(0);
    };
    const onQueryInput = () => {
      if (isEnabled()) schedule(DEBOUNCE_MS);
    };
    const onQueryCommit = () => {
      if (isEnabled()) schedule(0);
    };

    if (enabledEl) enabledEl.addEventListener("change", onToggle);
    if (modeEl) modeEl.addEventListener("change", onModeChange);
    if (queryEl) {
      queryEl.addEventListener("input", onQueryInput);
      queryEl.addEventListener("search", onQueryCommit);
      queryEl.addEventListener("change", onQueryCommit);
    }

    activeCleanup = () => {
      cancelPending();
      if (enabledEl) enabledEl.removeEventListener("change", onToggle);
      if (modeEl) modeEl.removeEventListener("change", onModeChange);
      if (queryEl) {
        queryEl.removeEventListener("input", onQueryInput);
        queryEl.removeEventListener("search", onQueryCommit);
        queryEl.removeEventListener("change", onQueryCommit);
      }
    };

    if (isEnabled()) {
      schedule(0);
    } else {
      clearLayer("Lớp đường và ngõ đang tắt.");
    }

    return function setViewport(bbox) {
      viewport = normalizeViewport(bbox);
      if (!isEnabled() || !viewport || isTooWide(viewport)) {
        schedule(0);
        return;
      }
      schedule(DEBOUNCE_MS, true);
    };
  }

  window.createRoadLayer = createRoadLayer;
})();
