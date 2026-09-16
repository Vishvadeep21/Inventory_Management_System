/**
 * Peiro Atelier — Milestone 6
 * Size-run stock in · sales return · edit SKU · global search · tools · dashboard
 */

(() => {
  const state = {
    page: "dashboard",
    pageNum: 1,
    pageSize: 50,
    total: 0,
    loading: false,
    unlocked: false,
    settings: null,
  };

  const $ = (id) => document.getElementById(id);

  const els = {
    sidebar: $("sidebar"),
    backdrop: $("sidebarBackdrop"),
    btnMenu: $("btnMenu"),
    connectionBadge: $("connectionBadge"),
    connectionBadgeMobile: $("connectionBadgeMobile"),
    navLowBadge: $("navLowBadge"),
    statSkus: $("statSkus"),
    statStock: $("statStock"),
    statValue: $("statValue"),
    statLow: $("statLow"),
    // stock in
    formStockIn: $("formStockIn"),
    inBarcode: $("inBarcode"),
    inQty: $("inQty"),
    inDate: $("inDate"),
    btnScanIn: $("btnScanIn"),
    inScanHint: $("inScanHint"),
    inPreview: $("inPreview"),
    inMsg: $("inMsg"),
    inHistoryBody: $("inHistoryBody"),
    btnRefreshInHist: $("btnRefreshInHist"),
    // sale
    formSale: $("formSale"),
    saleBarcode: $("saleBarcode"),
    saleQty: $("saleQty"),
    saleDate: $("saleDate"),
    btnScanSale: $("btnScanSale"),
    saleScanHint: $("saleScanHint"),
    salePreview: $("salePreview"),
    saleMsg: $("saleMsg"),
    saleHistoryBody: $("saleHistoryBody"),
    btnRefreshSaleHist: $("btnRefreshSaleHist"),
    // notifications
    lowStockBadge: $("lowStockBadge"),
    lowStockList: $("lowStockList"),
    btnRefreshLow: $("btnRefreshLow"),
    // catalogue
    formAddArticle: $("formAddArticle"),
    addMsg: $("addMsg"),
    search: $("searchInput"),
    series: $("filterSeries"),
    article: $("filterArticle"),
    colour: $("filterColour"),
    size: $("filterSize"),
    leather: $("filterLeather"),
    body: $("productsBody"),
    mobileList: $("mobileList"),
    resultSummary: $("resultSummary"),
    pageInfo: $("pageInfo"),
    btnPrev: $("btnPrev"),
    btnNext: $("btnNext"),
    btnClear: $("btnClear"),
    btnRefresh: $("btnRefresh"),
    toast: $("toast"),
  };

  let searchTimer = null;
  let previewTimers = {};

  // Default dates = today
  const today = new Date().toISOString().slice(0, 10);
  if (els.inDate) els.inDate.value = today;
  if (els.saleDate) els.saleDate.value = today;
  const newArticleDate = document.getElementById("newArticleDate");
  if (newArticleDate) newArticleDate.value = today;
  const adjDate = document.getElementById("adjDate");
  if (adjDate) adjDate.value = today;
  const runDate = document.getElementById("runDate");
  if (runDate) runDate.value = today;
  const retDate = document.getElementById("retDate");
  if (retDate) retDate.value = today;
  const reportFrom = document.getElementById("reportFrom");
  const reportTo = document.getElementById("reportTo");
  if (reportTo) reportTo.value = today;
  if (reportFrom) {
    // First day of current month
    const d = new Date();
    reportFrom.value = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-01`;
  }

  // ---------- helpers ----------
  function formatInr(n) {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: "INR",
      maximumFractionDigits: 0,
    }).format(n || 0);
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;");
  }

  function stockClass(stock) {
    if (stock === 0) return "stock-zero";
    if (stock < 3) return "stock-low";
    return "";
  }

  function seriesPill(series) {
    const cls = series === "K" ? "pill-k" : "pill-a";
    return `<span class="pill ${cls}">${escapeHtml(series)}</span>`;
  }

  function showToast(message, kind = "ok") {
    els.toast.hidden = false;
    els.toast.textContent = message;
    els.toast.className = `toast ${kind}`;
    clearTimeout(showToast._t);
    showToast._t = setTimeout(() => {
      els.toast.hidden = true;
    }, 3200);
  }

  function setFormMsg(el, text, kind) {
    if (!el) return;
    if (!text) {
      el.hidden = true;
      el.textContent = "";
      return;
    }
    el.hidden = false;
    el.textContent = text;
    el.className = `form-msg ${kind}`;
  }

  function setOnline(ok, text) {
    const cls = ok ? "badge badge-ok" : "badge badge-err";
    els.connectionBadge.textContent = text;
    els.connectionBadge.className = cls;
    if (els.connectionBadgeMobile) {
      els.connectionBadgeMobile.textContent = ok ? "Online" : "Offline";
      els.connectionBadgeMobile.className = cls;
    }
  }

  // ---------- access lock ----------
  function isUnlocked() {
    if (!state.settings?.access_lock_enabled || !state.settings?.has_pin) return true;
    return sessionStorage.getItem("peiro_unlocked") === "1";
  }

  function setUnlocked(on) {
    state.unlocked = on;
    if (on) sessionStorage.setItem("peiro_unlocked", "1");
    else sessionStorage.removeItem("peiro_unlocked");
    const lock = document.getElementById("lockScreen");
    const layout = document.getElementById("appLayout");
    const btnLock = document.getElementById("btnLockNow");
    if (lock) lock.hidden = on;
    if (layout) layout.style.visibility = on ? "visible" : "hidden";
    if (btnLock) {
      btnLock.hidden = !(state.settings?.access_lock_enabled && state.settings?.has_pin);
    }
  }

  async function enforceLock() {
    try {
      const res = await fetch("/api/settings");
      if (res.ok) state.settings = await res.json();
    } catch (_) {
      state.settings = { access_lock_enabled: false, has_pin: false };
    }
    if (isUnlocked()) {
      setUnlocked(true);
      return true;
    }
    setUnlocked(false);
    return false;
  }

  // ---------- navigation ----------
  function showPage(pageId) {
    state.page = pageId;
    document.querySelectorAll(".nav-item").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.page === pageId);
    });
    document.querySelectorAll(".page").forEach((sec) => {
      const match = sec.dataset.page === pageId;
      sec.hidden = !match;
      sec.classList.toggle("active", match);
    });
    // Hide the common SKU header stats on Dashboard only
    const commonStats = document.getElementById("commonStats");
    if (commonStats) {
      commonStats.classList.toggle("is-hidden", pageId === "dashboard");
    }
    closeMobileSidebar();
    if (pageId === "dashboard") {
      loadDashboard();
    } else if (pageId === "stock-in") {
      loadTypeHistory("production", els.inHistoryBody);
      fillArticleSelect("runArticle");
      setTimeout(() => armScanner("in", false), 100);
    } else if (pageId === "sales") {
      loadTypeHistory("sale", els.saleHistoryBody);
      setTimeout(() => armScanner("sale", false), 100);
    } else if (pageId === "notifications") {
      loadLowStock();
    } else if (pageId === "catalogue") {
      loadFilters().then(loadProducts).catch(console.error);
    } else if (pageId === "tools") {
      loadToolsPage();
    } else if (pageId === "settings") {
      loadSettingsForm();
    }
  }

  async function fillArticleSelect(selectId, keepValue) {
    const sel = document.getElementById(selectId);
    if (!sel) return;
    try {
      const res = await fetch("/api/products/filters");
      if (!res.ok) return;
      const data = await res.json();
      const current = keepValue || sel.value;
      sel.innerHTML = '<option value="">Select article…</option>';
      (data.articles || []).forEach((a) => {
        const opt = document.createElement("option");
        opt.value = a;
        opt.textContent = a;
        sel.appendChild(opt);
      });
      if (current && [...sel.options].some((o) => o.value === current)) {
        sel.value = current;
      }
    } catch (e) {
      console.error(e);
    }
  }

  async function loadToolsPage() {
    await Promise.all([
      fillArticleSelect("matrixArticle"),
      fillArticleSelect("labelArticle"),
    ]);
    // Reset colour/size until article chosen
    const lc = document.getElementById("labelColour");
    const ls = document.getElementById("labelSize");
    if (lc) lc.innerHTML = '<option value="">All colours</option>';
    if (ls) ls.innerHTML = '<option value="">All sizes</option>';
  }

  async function loadLabelFiltersForArticle() {
    const art = document.getElementById("labelArticle")?.value;
    const colourSel = document.getElementById("labelColour");
    const sizeSel = document.getElementById("labelSize");
    const hint = document.getElementById("labelHint");
    if (!colourSel || !sizeSel) return;
    if (!art) {
      colourSel.innerHTML = '<option value="">All colours</option>';
      sizeSel.innerHTML = '<option value="">All sizes</option>';
      if (hint) hint.textContent = "Select an article to load colours and sizes.";
      return;
    }
    try {
      // Use matrix endpoint — has distinct colours & sizes for the article
      const res = await fetch(`/api/matrix?article=${encodeURIComponent(art)}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed");
      colourSel.innerHTML =
        '<option value="">All colours</option>' +
        (data.colours || [])
          .map((c) => `<option value="${escapeHtml(c)}">${escapeHtml(c)}</option>`)
          .join("");
      sizeSel.innerHTML =
        '<option value="">All sizes</option>' +
        (data.sizes || [])
          .map((s) => `<option value="${s}">Size ${s}</option>`)
          .join("");
      const n =
        (data.colours?.length || 0) * (data.sizes?.length || 0) || data.total_pairs;
      if (hint) {
        hint.textContent = `${art}: ${data.colours?.length || 0} colours × ${data.sizes?.length || 0} sizes available for labels.`;
      }
    } catch (e) {
      if (hint) hint.textContent = e.message || "Could not load filters.";
    }
  }

  async function loadMatrix() {
    const art = document.getElementById("matrixArticle")?.value;
    const meta = document.getElementById("matrixMeta");
    const head = document.getElementById("matrixHead");
    const body = document.getElementById("matrixBody");
    if (!art) {
      if (meta) meta.textContent = "Select an article first.";
      return;
    }
    try {
      const res = await fetch(`/api/matrix?article=${encodeURIComponent(art)}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Matrix failed");
      if (meta) {
        meta.textContent = `${data.article} · ${data.leather} · Series ${data.series} · ${data.total_pairs} pairs on hand`;
      }
      head.innerHTML = `<tr><th>Colour</th>${data.sizes
        .map((s) => `<th>${s}</th>`)
        .join("")}<th>Row</th></tr>`;
      body.innerHTML = data.colours
        .map((colour) => {
          let rowSum = 0;
          const cells = data.sizes
            .map((sz) => {
              const cell = data.cells[colour]?.[String(sz)];
              if (!cell) return `<td class="stock-zero">—</td>`;
              rowSum += cell.stock;
              const cls =
                cell.stock === 0
                  ? "stock-zero"
                  : cell.stock < 3
                    ? "stock-low"
                    : "stock-ok";
              return `<td class="stock-cell ${cls}" title="${escapeHtml(cell.barcode)}">${cell.stock}</td>`;
            })
            .join("");
          return `<tr><td><strong>${escapeHtml(colour)}</strong></td>${cells}<td class="stock-cell"><strong>${rowSum}</strong></td></tr>`;
        })
        .join("");
    } catch (e) {
      if (meta) meta.textContent = e.message || "Could not load matrix";
      body.innerHTML = `<tr class="empty-row"><td>Could not load matrix</td></tr>`;
    }
  }

  function openMobileSidebar() {
    els.sidebar.classList.add("open");
    els.backdrop.hidden = false;
  }

  function closeMobileSidebar() {
    els.sidebar.classList.remove("open");
    els.backdrop.hidden = true;
  }

  document.querySelectorAll(".nav-item").forEach((btn) => {
    btn.addEventListener("click", () => showPage(btn.dataset.page));
  });

  if (els.btnMenu) els.btnMenu.addEventListener("click", openMobileSidebar);
  if (els.backdrop) els.backdrop.addEventListener("click", closeMobileSidebar);

  // ---------- stats ----------
  function updateStats(stats) {
    if (!stats) return;
    els.statSkus.textContent = stats.total_skus.toLocaleString("en-IN");
    els.statStock.textContent = stats.total_stock.toLocaleString("en-IN");
    els.statValue.textContent = formatInr(stats.total_mrp_value);
    els.statLow.textContent = (stats.low_stock_count ?? 0).toLocaleString("en-IN");
    els.navLowBadge.textContent = String(stats.low_stock_count ?? 0);
    if (els.lowStockBadge) els.lowStockBadge.textContent = String(stats.low_stock_count ?? 0);
  }

  // ---------- dashboard + charts ----------
  const chartInstances = {};

  const chartColors = {
    grid: "rgba(255,255,255,0.08)",
    text: "#a3a3a3",
    bar: "rgba(229, 229, 229, 0.85)",
    barAccent: "rgba(251, 191, 36, 0.85)",
    line: "rgba(134, 239, 172, 0.95)",
    lineFill: "rgba(134, 239, 172, 0.12)",
    line2: "rgba(248, 113, 113, 0.9)",
    palette: [
      "#e5e5e5",
      "#a3a3a3",
      "#fbbf24",
      "#86efac",
      "#f87171",
      "#93c5fd",
      "#c4b5fd",
      "#fdba74",
    ],
  };

  function destroyChart(key) {
    if (chartInstances[key]) {
      chartInstances[key].destroy();
      delete chartInstances[key];
    }
  }

  function baseChartOptions(extra = {}) {
    return {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          labels: { color: chartColors.text, boxWidth: 12, font: { size: 11 } },
        },
        tooltip: {
          backgroundColor: "#1a1a1a",
          titleColor: "#f2f2f2",
          bodyColor: "#d4d4d4",
          borderColor: "rgba(255,255,255,0.12)",
          borderWidth: 1,
        },
      },
      scales: {
        x: {
          ticks: { color: chartColors.text, maxRotation: 45, minRotation: 0 },
          grid: { color: chartColors.grid },
        },
        y: {
          beginAtZero: true,
          ticks: { color: chartColors.text, precision: 0 },
          grid: { color: chartColors.grid },
        },
      },
      ...extra,
    };
  }

  function renderSalesCharts(analytics) {
    if (typeof Chart === "undefined") {
      console.warn("Chart.js not loaded");
      return;
    }

    const hasSales = (analytics.total_pairs || 0) > 0;

    // Top articles (horizontal bar)
    destroyChart("top");
    const emptyTop = document.getElementById("emptyTopArticles");
    const canvasTop = document.getElementById("chartTopArticles");
    if (emptyTop) emptyTop.hidden = hasSales && analytics.top_articles.length > 0;
    if (canvasTop) canvasTop.style.display =
      hasSales && analytics.top_articles.length ? "block" : "none";
    if (hasSales && analytics.top_articles.length && canvasTop) {
      const rows = [...analytics.top_articles].reverse(); // highest at top
      chartInstances.top = new Chart(canvasTop, {
        type: "bar",
        data: {
          labels: rows.map((r) => r.article),
          datasets: [
            {
              label: "Pairs sold",
              data: rows.map((r) => r.pairs),
              backgroundColor: rows.map((_, i) =>
                i === rows.length - 1 ? chartColors.barAccent : chartColors.bar
              ),
              borderRadius: 6,
            },
          ],
        },
        options: {
          ...baseChartOptions(),
          indexAxis: "y",
          plugins: {
            ...baseChartOptions().plugins,
            legend: { display: false },
          },
        },
      });
    }

    // Weekly line
    destroyChart("weekly");
    const emptyW = document.getElementById("emptyWeekly");
    const canvasW = document.getElementById("chartWeekly");
    const weekHas = analytics.weekly.some((p) => p.pairs > 0);
    if (emptyW) emptyW.hidden = weekHas;
    if (canvasW) canvasW.style.display = weekHas ? "block" : "none";
    if (weekHas && canvasW) {
      chartInstances.weekly = new Chart(canvasW, {
        type: "line",
        data: {
          labels: analytics.weekly.map((p) => p.label),
          datasets: [
            {
              label: "Pairs",
              data: analytics.weekly.map((p) => p.pairs),
              borderColor: chartColors.line,
              backgroundColor: chartColors.lineFill,
              fill: true,
              tension: 0.35,
              pointRadius: 3,
              pointBackgroundColor: chartColors.line,
            },
            {
              label: "Value (₹ thousands)",
              data: analytics.weekly.map((p) => Math.round(p.value / 1000)),
              borderColor: chartColors.line2,
              backgroundColor: "transparent",
              fill: false,
              tension: 0.35,
              pointRadius: 2,
              yAxisID: "y1",
            },
          ],
        },
        options: {
          ...baseChartOptions(),
          scales: {
            x: baseChartOptions().scales.x,
            y: {
              ...baseChartOptions().scales.y,
              title: { display: true, text: "Pairs", color: chartColors.text },
            },
            y1: {
              position: "right",
              beginAtZero: true,
              grid: { drawOnChartArea: false },
              ticks: { color: chartColors.text },
              title: {
                display: true,
                text: "₹ '000",
                color: chartColors.text,
              },
            },
          },
        },
      });
    }

    // Monthly bars
    destroyChart("monthly");
    const emptyM = document.getElementById("emptyMonthly");
    const canvasM = document.getElementById("chartMonthly");
    const monthHas = analytics.monthly.some((p) => p.pairs > 0);
    if (emptyM) emptyM.hidden = monthHas;
    if (canvasM) canvasM.style.display = monthHas ? "block" : "none";
    if (monthHas && canvasM) {
      chartInstances.monthly = new Chart(canvasM, {
        type: "bar",
        data: {
          labels: analytics.monthly.map((p) => p.label),
          datasets: [
            {
              label: "Pairs sold",
              data: analytics.monthly.map((p) => p.pairs),
              backgroundColor: chartColors.bar,
              borderRadius: 6,
            },
          ],
        },
        options: {
          ...baseChartOptions(),
          plugins: {
            ...baseChartOptions().plugins,
            legend: { display: false },
          },
        },
      });
    }

    // Colours doughnut
    destroyChart("colours");
    const emptyC = document.getElementById("emptyColours");
    const canvasC = document.getElementById("chartColours");
    const colourHas = analytics.top_colours.some((p) => p.pairs > 0);
    if (emptyC) emptyC.hidden = colourHas;
    if (canvasC) canvasC.style.display = colourHas ? "block" : "none";
    if (colourHas && canvasC) {
      chartInstances.colours = new Chart(canvasC, {
        type: "doughnut",
        data: {
          labels: analytics.top_colours.map((p) => p.label),
          datasets: [
            {
              data: analytics.top_colours.map((p) => p.pairs),
              backgroundColor: analytics.top_colours.map(
                (_, i) => chartColors.palette[i % chartColors.palette.length]
              ),
              borderColor: "#161616",
              borderWidth: 2,
            },
          ],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: {
            legend: {
              position: "bottom",
              labels: { color: chartColors.text, boxWidth: 10, font: { size: 11 } },
            },
            tooltip: baseChartOptions().plugins.tooltip,
          },
        },
      });
    }
  }

  async function loadDashboard() {
    try {
      const [resDash, resAnalytics] = await Promise.all([
        fetch("/api/dashboard"),
        fetch("/api/analytics/sales?top_n=10"),
      ]);
      if (!resDash.ok) throw new Error("dashboard");
      const d = await resDash.json();
      const analytics = resAnalytics.ok
        ? await resAnalytics.json()
        : {
            total_pairs: 0,
            total_value: 0,
            top_articles: [],
            weekly: [],
            monthly: [],
            top_colours: [],
          };

      const dateLabel = document.getElementById("dashDateLabel");
      if (dateLabel) {
        dateLabel.textContent = `Sales & factory analysis · ${d.date}`;
      }
      const set = (id, v) => {
        const el = document.getElementById(id);
        if (el) el.textContent = v;
      };
      set("dashInPairs", `${d.stock_in_pairs.toLocaleString("en-IN")} pairs`);
      set("dashInMoves", `${d.stock_in_moves} stock-in entries`);
      set("dashSalePairs", `${d.sales_pairs.toLocaleString("en-IN")} pairs`);
      set("dashSaleValue", formatInr(d.sales_value));
      set("dashLow", String(d.low_stock_count));
      set(
        "dashAllSales",
        `${(analytics.total_pairs || 0).toLocaleString("en-IN")} pairs`
      );
      set("dashAllValue", formatInr(analytics.total_value || 0));
      els.navLowBadge.textContent = String(d.low_stock_count);
      updateStats({
        total_skus: d.total_skus,
        total_stock: d.total_stock,
        total_mrp_value: d.total_mrp_value,
        low_stock_count: d.low_stock_count,
      });

      // Top articles table
      const topBody = document.getElementById("topArticlesBody");
      if (topBody) {
        if (!analytics.top_articles?.length) {
          topBody.innerHTML = `<tr class="empty-row"><td colspan="5">No sales yet — graphs fill as you record sales.</td></tr>`;
        } else {
          topBody.innerHTML = analytics.top_articles
            .map(
              (r, i) => `
            <tr>
              <td>${i + 1}</td>
              <td class="barcode">${escapeHtml(r.article)}</td>
              <td>${escapeHtml(r.series)}</td>
              <td>${r.pairs.toLocaleString("en-IN")}</td>
              <td>${formatInr(r.value)}</td>
            </tr>`
            )
            .join("");
        }
      }

      const lowList = document.getElementById("dashLowList");
      if (lowList) {
        if (!d.low_stock_items.length) {
          lowList.innerHTML = `<p class="muted">No low-stock items right now.</p>`;
        } else {
          lowList.innerHTML = d.low_stock_items
            .map(
              (p) => `
            <div class="low-stock-item">
              <div>
                <div class="barcode">${escapeHtml(p.barcode)}</div>
                <div class="meta">${escapeHtml(p.article)} · ${escapeHtml(p.colour)} · Size ${p.size}</div>
              </div>
              <span class="qty">${p.stock} left</span>
            </div>`
            )
            .join("");
        }
      }

      renderSalesCharts(analytics);
    } catch (e) {
      console.error(e);
    }
  }

  // ---------- settings ----------
  async function loadSettingsForm() {
    try {
      const res = await fetch("/api/settings");
      if (!res.ok) throw new Error("settings");
      state.settings = await res.json();
      const th = document.getElementById("setThreshold");
      const en = document.getElementById("setLockEnabled");
      const status = document.getElementById("pinStatus");
      if (th) th.value = state.settings.low_stock_threshold;
      if (en) en.checked = !!state.settings.access_lock_enabled;
      if (status) {
        status.textContent = state.settings.access_lock_enabled && state.settings.has_pin
          ? "PIN lock is ON."
          : "PIN lock is currently off.";
      }
      const btnLock = document.getElementById("btnLockNow");
      if (btnLock) {
        btnLock.hidden = !(state.settings.access_lock_enabled && state.settings.has_pin);
      }
    } catch (e) {
      console.error(e);
    }
  }

  async function loadStats() {
    try {
      const res = await fetch("/api/stats");
      if (!res.ok) throw new Error("stats");
      updateStats(await res.json());
    } catch (e) {
      console.error(e);
    }
  }

  async function checkHealth() {
    try {
      const res = await fetch("/api/health");
      if (!res.ok) throw new Error("unhealthy");
      const data = await res.json();
      setOnline(true, `Online · ${data.product_count} SKUs`);
    } catch {
      setOnline(false, "Offline");
    }
  }

  // ---------- barcode scanner ----------
  function disarmScanner(formKey) {
    const isIn = formKey === "in";
    const inputEl = isIn ? els.inBarcode : els.saleBarcode;
    const btnEl = isIn ? els.btnScanIn : els.btnScanSale;
    const hintEl = isIn ? els.inScanHint : els.saleScanHint;
    if (!inputEl) return;
    inputEl.classList.remove("scan-armed");
    inputEl.dataset.scanArmed = "0";
    if (btnEl) {
      btnEl.classList.remove("is-armed");
      btnEl.textContent = "Scan barcode";
    }
    if (hintEl) {
      hintEl.classList.remove("armed");
      hintEl.textContent = "Click Scan, then pull the scanner trigger.";
    }
  }

  function armScanner(formKey, clear = true) {
    const isIn = formKey === "in";
    const inputEl = isIn ? els.inBarcode : els.saleBarcode;
    const btnEl = isIn ? els.btnScanIn : els.btnScanSale;
    const hintEl = isIn ? els.inScanHint : els.saleScanHint;
    const previewEl = isIn ? els.inPreview : els.salePreview;
    if (!inputEl) return;

    disarmScanner("in");
    disarmScanner("sale");

    if (clear) inputEl.value = "";
    inputEl.classList.add("scan-armed");
    inputEl.dataset.scanArmed = "1";
    if (btnEl) {
      btnEl.classList.add("is-armed");
      btnEl.textContent = "Ready…";
    }
    if (hintEl) {
      hintEl.classList.add("armed");
      hintEl.textContent = "Point scanner here and pull the trigger…";
    }
    if (clear) {
      previewEl.className = "sku-preview muted";
      previewEl.textContent = "Waiting for scan…";
    }
    inputEl.focus();
    inputEl.select();
  }

  async function previewBarcode(inputEl, previewEl) {
    const code = inputEl.value.trim().toUpperCase();
    if (inputEl.value !== code) inputEl.value = code;
    if (!code) {
      previewEl.className = "sku-preview muted";
      previewEl.textContent = "Scan or enter a barcode to preview SKU";
      return false;
    }
    previewEl.className = "sku-preview muted";
    previewEl.textContent = "Looking up…";
    try {
      const res = await fetch(`/api/products/${encodeURIComponent(code)}`);
      if (!res.ok) {
        previewEl.textContent = "Barcode not found in catalog";
        return false;
      }
      const p = await res.json();
      inputEl.value = p.barcode;
      previewEl.className = "sku-preview ready";
      previewEl.innerHTML = `
        <strong>${escapeHtml(p.barcode)}</strong> ·
        ${escapeHtml(p.article)} · ${escapeHtml(p.colour)} · Size ${p.size} ·
        Stock <strong class="${stockClass(p.stock)}">${p.stock}</strong> ·
        ${formatInr(p.mrp)}`;
      return true;
    } catch {
      previewEl.textContent = "Lookup failed";
      return false;
    }
  }

  function schedulePreview(inputEl, previewEl, key) {
    clearTimeout(previewTimers[key]);
    previewTimers[key] = setTimeout(() => previewBarcode(inputEl, previewEl), 280);
  }

  async function onBarcodeScanned(formKey) {
    const isIn = formKey === "in";
    const inputEl = isIn ? els.inBarcode : els.saleBarcode;
    const previewEl = isIn ? els.inPreview : els.salePreview;
    const qtyEl = isIn ? els.inQty : els.saleQty;
    const ok = await previewBarcode(inputEl, previewEl);
    disarmScanner(formKey);
    if (ok) {
      showToast(`Scanned ${inputEl.value}`, "ok");
      qtyEl.focus();
      qtyEl.select();
    } else {
      showToast("Barcode not found — try again", "err");
      armScanner(formKey, true);
    }
  }

  function wireBarcodeScanner(formKey) {
    const isIn = formKey === "in";
    const inputEl = isIn ? els.inBarcode : els.saleBarcode;
    const previewEl = isIn ? els.inPreview : els.salePreview;
    const btnEl = isIn ? els.btnScanIn : els.btnScanSale;

    btnEl.addEventListener("click", () => armScanner(formKey, true));

    inputEl.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        if (!inputEl.value.trim()) {
          armScanner(formKey, true);
          return;
        }
        onBarcodeScanned(formKey);
      }
    });

    inputEl.addEventListener("input", () => {
      const start = inputEl.selectionStart;
      const end = inputEl.selectionEnd;
      const upper = inputEl.value.toUpperCase();
      if (inputEl.value !== upper) {
        inputEl.value = upper;
        try {
          inputEl.setSelectionRange(start, end);
        } catch (_) {}
      }
      schedulePreview(inputEl, previewEl, formKey);
    });
  }

  wireBarcodeScanner("in");
  wireBarcodeScanner("sale");

  // ---------- stock forms ----------
  els.formStockIn.addEventListener("submit", async (e) => {
    e.preventDefault();
    setFormMsg(els.inMsg, "", "");
    const payload = {
      barcode: els.inBarcode.value.trim().toUpperCase(),
      quantity: Number(els.inQty.value),
      movement_date: els.inDate.value || today,
    };
    try {
      const res = await fetch("/api/stock/in", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const detail = data.detail || "Stock in failed";
        const msg = typeof detail === "string" ? detail : JSON.stringify(detail);
        setFormMsg(els.inMsg, msg, "err");
        showToast(msg, "err");
        return;
      }
      setFormMsg(els.inMsg, data.message, "ok");
      showToast(data.message, "ok");
      els.inQty.value = "1";
      await Promise.all([loadStats(), loadTypeHistory("production", els.inHistoryBody)]);
      armScanner("in", true);
    } catch {
      setFormMsg(els.inMsg, "Network error", "err");
      showToast("Network error", "err");
    }
  });

  els.formSale.addEventListener("submit", async (e) => {
    e.preventDefault();
    setFormMsg(els.saleMsg, "", "");
    const payload = {
      barcode: els.saleBarcode.value.trim().toUpperCase(),
      quantity: Number(els.saleQty.value),
      movement_date: els.saleDate.value || today,
    };
    try {
      const res = await fetch("/api/stock/sale", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const detail = data.detail || "Sale failed";
        const msg = typeof detail === "string" ? detail : JSON.stringify(detail);
        setFormMsg(els.saleMsg, msg, "err");
        showToast(msg, "err");
        return;
      }
      setFormMsg(els.saleMsg, data.message, "ok");
      showToast(data.message, "ok");
      els.saleQty.value = "1";
      await Promise.all([loadStats(), loadTypeHistory("sale", els.saleHistoryBody)]);
      armScanner("sale", true);
    } catch {
      setFormMsg(els.saleMsg, "Network error", "err");
      showToast("Network error", "err");
    }
  });

  // ---------- history snippets ----------
  async function loadTypeHistory(type, tbody) {
    if (!tbody) return;
    try {
      const res = await fetch(
        `/api/stock/history?movement_type=${encodeURIComponent(type)}&page_size=15`
      );
      if (!res.ok) throw new Error("history");
      const data = await res.json();
      if (!data.items.length) {
        tbody.innerHTML = `<tr class="empty-row"><td colspan="5">No ${type === "sale" ? "sales" : "stock-in"} yet</td></tr>`;
        return;
      }
      tbody.innerHTML = data.items
        .map((m) => {
          const sign = m.direction === "in" ? "+" : "−";
          const d = m.movement_date || (m.created_at || "").slice(0, 10);
          return `
          <tr>
            <td>${escapeHtml(d)}</td>
            <td class="barcode">${escapeHtml(m.barcode)}</td>
            <td>${escapeHtml(m.article || "—")}${m.size != null ? " · " + m.size : ""}</td>
            <td>${sign}${m.quantity}</td>
            <td>${m.stock_before} → ${m.stock_after}</td>
          </tr>`;
        })
        .join("");
    } catch {
      tbody.innerHTML = `<tr class="empty-row"><td colspan="5">Could not load history</td></tr>`;
    }
  }

  els.btnRefreshInHist.addEventListener("click", () =>
    loadTypeHistory("production", els.inHistoryBody)
  );
  els.btnRefreshSaleHist.addEventListener("click", () =>
    loadTypeHistory("sale", els.saleHistoryBody)
  );

  // ---------- low stock ----------
  async function loadLowStock() {
    try {
      const res = await fetch("/api/stock/low");
      if (!res.ok) throw new Error("low");
      const data = await res.json();
      els.lowStockBadge.textContent = String(data.count);
      els.navLowBadge.textContent = String(data.count);
      if (!data.items.length) {
        els.lowStockList.innerHTML =
          '<p class="muted">No low-stock items (stock 1–2 pairs).</p>';
        return;
      }
      els.lowStockList.innerHTML = data.items
        .map(
          (p) => `
        <div class="low-stock-item">
          <div>
            <div class="barcode">${escapeHtml(p.barcode)}</div>
            <div class="meta">${escapeHtml(p.article)} · ${escapeHtml(p.colour)} · Size ${p.size}</div>
          </div>
          <div style="display:flex;align-items:center;gap:0.5rem">
            <span class="qty">${p.stock} left</span>
            <button type="button" class="btn btn-ghost btn-sm" data-goto-in="${escapeHtml(p.barcode)}">Stock in</button>
          </div>
        </div>`
        )
        .join("");
    } catch {
      els.lowStockList.innerHTML = '<p class="muted">Could not load alerts.</p>';
    }
  }

  els.btnRefreshLow.addEventListener("click", loadLowStock);

  document.body.addEventListener("click", (e) => {
    const goIn = e.target.closest("[data-goto-in]");
    if (goIn) {
      const code = goIn.getAttribute("data-goto-in");
      showPage("stock-in");
      els.inBarcode.value = code;
      previewBarcode(els.inBarcode, els.inPreview);
      els.inQty.focus();
      return;
    }
    const fillIn = e.target.closest("[data-fill-in]");
    if (fillIn) {
      showPage("stock-in");
      els.inBarcode.value = fillIn.getAttribute("data-fill-in");
      previewBarcode(els.inBarcode, els.inPreview);
      els.inQty.focus();
      return;
    }
    const fillSale = e.target.closest("[data-fill-sale]");
    if (fillSale) {
      showPage("sales");
      els.saleBarcode.value = fillSale.getAttribute("data-fill-sale");
      previewBarcode(els.saleBarcode, els.salePreview);
      els.saleQty.focus();
    }
  });

  // ---------- catalogue ----------
  function fillSelect(select, values, labelFn = (v) => v) {
    const current = select.value;
    const keepFirst = select.options[0];
    select.innerHTML = "";
    select.appendChild(keepFirst);
    values.forEach((v) => {
      const opt = document.createElement("option");
      opt.value = String(v);
      opt.textContent = labelFn(v);
      select.appendChild(opt);
    });
    if ([...select.options].some((o) => o.value === current)) select.value = current;
  }

  function actionButtons(barcode) {
    const b = escapeHtml(barcode);
    return `
      <div class="btn-row">
        <button type="button" class="btn btn-ghost btn-sm" data-fill-in="${b}">In</button>
        <button type="button" class="btn btn-ghost btn-sm" data-fill-sale="${b}">Sale</button>
        <button type="button" class="btn btn-ghost btn-sm" data-edit-sku="${b}">Edit</button>
      </div>`;
  }

  function renderTable(items) {
    if (!items.length) {
      els.body.innerHTML = `<tr class="empty-row"><td colspan="9">No products match your filters.</td></tr>`;
      return;
    }
    els.body.innerHTML = items
      .map(
        (p) => `
      <tr>
        <td class="barcode">${escapeHtml(p.barcode)}</td>
        <td>${escapeHtml(p.article)}</td>
        <td>${escapeHtml(p.colour)}</td>
        <td>${p.size}</td>
        <td>${formatInr(p.mrp)}</td>
        <td>${escapeHtml(p.leather)}</td>
        <td class="${stockClass(p.stock)}">${p.stock}</td>
        <td>${seriesPill(p.series)}</td>
        <td>${actionButtons(p.barcode)}</td>
      </tr>`
      )
      .join("");
  }

  function renderMobile(items) {
    if (!items.length) {
      els.mobileList.innerHTML = `<div class="sku-card"><p class="muted" style="margin:0;text-align:center">No products match.</p></div>`;
      return;
    }
    els.mobileList.innerHTML = items
      .map(
        (p) => `
      <article class="sku-card">
        <div class="sku-card-top">
          <div class="barcode">${escapeHtml(p.barcode)}</div>
          ${seriesPill(p.series)}
        </div>
        <div class="sku-meta">
          <div><span>Article</span><strong>${escapeHtml(p.article)}</strong></div>
          <div><span>Colour</span><strong>${escapeHtml(p.colour)}</strong></div>
          <div><span>Size</span><strong>${p.size}</strong></div>
          <div><span>Stock</span><strong class="${stockClass(p.stock)}">${p.stock}</strong></div>
          <div><span>MRP</span><strong>${formatInr(p.mrp)}</strong></div>
          <div><span>Leather</span><strong>${escapeHtml(p.leather)}</strong></div>
        </div>
        ${actionButtons(p.barcode)}
      </article>`
      )
      .join("");
  }

  function queryParams() {
    const params = new URLSearchParams();
    params.set("page", String(state.pageNum));
    params.set("page_size", String(state.pageSize));
    const q = els.search.value.trim();
    if (q) params.set("q", q);
    if (els.series.value) params.set("series", els.series.value);
    if (els.article.value) params.set("article", els.article.value);
    if (els.colour.value) params.set("colour", els.colour.value);
    if (els.size.value) params.set("size", els.size.value);
    if (els.leather.value) params.set("leather", els.leather.value);
    return params;
  }

  function updatePagination() {
    const totalPages = Math.max(1, Math.ceil(state.total / state.pageSize));
    els.pageInfo.textContent = `Page ${state.pageNum} of ${totalPages}`;
    els.btnPrev.disabled = state.pageNum <= 1 || state.loading;
    els.btnNext.disabled = state.pageNum >= totalPages || state.loading;
  }

  function fillDatalist(listId, values) {
    const list = document.getElementById(listId);
    if (!list) return;
    const defaults =
      listId === "leatherList"
        ? ["SYNTHETIC", "NUBUCK", "MILLED", "CRUST"]
        : ["BLACK", "TAN", "BROWN", "CHIKU"];
    const merged = [...new Set([...defaults, ...(values || [])])].sort();
    list.innerHTML = merged
      .map((v) => `<option value="${escapeHtml(v)}"></option>`)
      .join("");
  }

  function ensureColourChip(name) {
    const colour = String(name || "")
      .trim()
      .toUpperCase();
    if (!colour) return;
    const row = document.getElementById("colourChips");
    if (!row) return;
    const existing = [...row.querySelectorAll("input")].find(
      (i) => i.value === colour
    );
    if (existing) {
      existing.checked = true;
      return;
    }
    const label = document.createElement("label");
    label.className = "chip";
    label.innerHTML = `<input type="checkbox" value="${escapeHtml(colour)}" checked /> ${escapeHtml(colour)}`;
    row.appendChild(label);
  }

  function addCustomColoursFromInput() {
    const input = document.getElementById("customColours");
    if (!input) return;
    const parts = input.value
      .split(/[,;/|]+/)
      .map((s) => s.trim().toUpperCase())
      .filter(Boolean);
    parts.forEach(ensureColourChip);
    input.value = "";
    if (parts.length) {
      showToast(`Added colour(s): ${parts.join(", ")}`, "ok");
    }
  }

  async function loadFilters() {
    const res = await fetch("/api/products/filters");
    if (!res.ok) throw new Error("filters");
    const data = await res.json();
    fillSelect(els.series, data.series);
    fillSelect(els.article, data.articles);
    fillSelect(els.colour, data.colours);
    fillSelect(els.size, data.sizes, (v) => `Size ${v}`);
    fillSelect(els.leather, data.leathers);
    // Suggestions for add-article (still free-type any new value)
    fillDatalist("leatherList", data.leathers);
    fillDatalist("colourList", data.colours);
    // Article-only Excel picker
    const exportSelect = document.getElementById("exportArticleSelect");
    if (exportSelect) {
      const current = exportSelect.value;
      exportSelect.innerHTML = '<option value="">Select article…</option>';
      (data.articles || []).forEach((a) => {
        const opt = document.createElement("option");
        opt.value = a;
        opt.textContent = a;
        exportSelect.appendChild(opt);
      });
      if (current && [...exportSelect.options].some((o) => o.value === current)) {
        exportSelect.value = current;
      }
      const btnOne = document.getElementById("btnExportOneArticle");
      if (btnOne) btnOne.disabled = !exportSelect.value;
    }
  }

  async function loadProducts() {
    state.loading = true;
    els.resultSummary.textContent = "Loading products…";
    updatePagination();
    try {
      const res = await fetch(`/api/products?${queryParams().toString()}`);
      if (!res.ok) throw new Error("products");
      const data = await res.json();
      state.total = data.total;
      renderTable(data.items);
      renderMobile(data.items);
      updateStats(data.stats);
      const from = data.total === 0 ? 0 : (data.page - 1) * data.page_size + 1;
      const to = Math.min(data.page * data.page_size, data.total);
      els.resultSummary.textContent = `Showing ${from}–${to} of ${data.total} SKUs`;
    } catch {
      els.body.innerHTML = `<tr class="empty-row"><td colspan="9">Could not load products.</td></tr>`;
      els.resultSummary.textContent = "Connection error";
    } finally {
      state.loading = false;
      updatePagination();
    }
  }

  els.search.addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.pageNum = 1;
      loadProducts();
    }, 280);
  });
  [els.series, els.article, els.colour, els.size, els.leather].forEach((el) => {
    el.addEventListener("change", () => {
      state.pageNum = 1;
      loadProducts();
    });
  });
  els.btnPrev.addEventListener("click", () => {
    if (state.pageNum > 1) {
      state.pageNum -= 1;
      loadProducts();
    }
  });
  els.btnNext.addEventListener("click", () => {
    const totalPages = Math.max(1, Math.ceil(state.total / state.pageSize));
    if (state.pageNum < totalPages) {
      state.pageNum += 1;
      loadProducts();
    }
  });
  els.btnClear.addEventListener("click", () => {
    els.search.value = "";
    els.series.value = "";
    els.article.value = "";
    els.colour.value = "";
    els.size.value = "";
    els.leather.value = "";
    state.pageNum = 1;
    loadProducts();
  });
  els.btnRefresh.addEventListener("click", () => {
    loadFilters().then(loadProducts).catch(console.error);
    loadStats();
  });

  // ---------- add article ----------
  const btnAddCustomColour = document.getElementById("btnAddCustomColour");
  const customColoursInput = document.getElementById("customColours");
  if (btnAddCustomColour) {
    btnAddCustomColour.addEventListener("click", addCustomColoursFromInput);
  }
  if (customColoursInput) {
    customColoursInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        addCustomColoursFromInput();
      }
    });
  }

  function showArticleExport(article, count) {
    const bar = document.getElementById("articleExportBar");
    const text = document.getElementById("articleExportText");
    const link = document.getElementById("btnExportArticleExcel");
    if (!bar || !link) return;
    bar.hidden = false;
    text.textContent = `${article}: ${count} SKU(s) ready — download Excel for this article only.`;
    link.href = `/api/export/excel?article=${encodeURIComponent(article)}`;
    // Pre-select in the always-visible picker
    const exportSelect = document.getElementById("exportArticleSelect");
    if (exportSelect) {
      if (![...exportSelect.options].some((o) => o.value === article)) {
        const opt = document.createElement("option");
        opt.value = article;
        opt.textContent = article;
        exportSelect.appendChild(opt);
      }
      exportSelect.value = article;
      const btnOne = document.getElementById("btnExportOneArticle");
      if (btnOne) btnOne.disabled = false;
    }
  }

  const exportArticleSelect = document.getElementById("exportArticleSelect");
  const btnExportOneArticle = document.getElementById("btnExportOneArticle");
  if (exportArticleSelect && btnExportOneArticle) {
    exportArticleSelect.addEventListener("change", () => {
      btnExportOneArticle.disabled = !exportArticleSelect.value;
    });
    btnExportOneArticle.addEventListener("click", () => {
      const art = exportArticleSelect.value;
      if (!art) return;
      window.location.href = `/api/export/excel?article=${encodeURIComponent(art)}`;
    });
  }

  els.formAddArticle.addEventListener("submit", async (e) => {
    e.preventDefault();
    setFormMsg(els.addMsg, "", "");
    // Include any text still in the custom colour box
    addCustomColoursFromInput();

    const colours = [...document.querySelectorAll("#colourChips input:checked")].map(
      (c) => c.value
    );
    const sizes = [...document.querySelectorAll("#sizeChips input:checked")].map((c) =>
      Number(c.value)
    );
    const dateEl = document.getElementById("newArticleDate");
    const payload = {
      article: $("newArticle").value.trim(),
      leather: $("newLeather").value.trim(),
      mrp: Number($("newMrp").value),
      colours,
      sizes,
      added_date: (dateEl && dateEl.value) || today,
    };
    if (!colours.length) {
      setFormMsg(els.addMsg, "Select or add at least one colour.", "err");
      return;
    }
    try {
      const res = await fetch("/api/articles", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const detail = data.detail || "Could not add article";
        const msg = typeof detail === "string" ? detail : JSON.stringify(detail);
        setFormMsg(els.addMsg, msg, "err");
        showToast(msg, "err");
        return;
      }
      setFormMsg(els.addMsg, data.message, "ok");
      showToast(data.message, "ok");
      showArticleExport(data.article, data.created_count);
      $("newArticle").value = "";
      if (dateEl) dateEl.value = today;
      await Promise.all([loadStats(), loadFilters(), loadProducts()]);
    } catch {
      setFormMsg(els.addMsg, "Network error", "err");
      showToast("Network error", "err");
    }
  });

  // unlock / lock UI
  const btnUnlock = document.getElementById("btnUnlock");
  const lockPin = document.getElementById("lockPin");
  if (btnUnlock && lockPin) {
    const tryUnlock = async () => {
      const msg = document.getElementById("lockMsg");
      try {
        const res = await fetch("/api/access/verify", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ pin: lockPin.value }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          if (msg) {
            msg.hidden = false;
            msg.textContent = data.detail || "Incorrect PIN";
          }
          return;
        }
        if (msg) msg.hidden = true;
        setUnlocked(true);
        showToast("Unlocked", "ok");
        showPage(state.page || "dashboard");
      } catch {
        if (msg) {
          msg.hidden = false;
          msg.textContent = "Network error";
        }
      }
    };
    btnUnlock.addEventListener("click", tryUnlock);
    lockPin.addEventListener("keydown", (e) => {
      if (e.key === "Enter") tryUnlock();
    });
  }
  const btnLockNow = document.getElementById("btnLockNow");
  if (btnLockNow) {
    btnLockNow.addEventListener("click", () => {
      setUnlocked(false);
      if (lockPin) lockPin.value = "";
    });
  }

  document.body.addEventListener("click", (e) => {
    const jump = e.target.closest("[data-page-jump]");
    if (jump) {
      showPage(jump.getAttribute("data-page-jump"));
    }
  });

  const btnRefreshDash = document.getElementById("btnRefreshDash");
  if (btnRefreshDash) btnRefreshDash.addEventListener("click", loadDashboard);

  const formSettings = document.getElementById("formSettings");
  if (formSettings) {
    formSettings.addEventListener("submit", async (e) => {
      e.preventDefault();
      const msg = document.getElementById("settingsMsg");
      const pin = document.getElementById("setPin")?.value || "";
      const pin2 = document.getElementById("setPin2")?.value || "";
      const enabled = !!document.getElementById("setLockEnabled")?.checked;
      if (enabled && pin && pin !== pin2) {
        setFormMsg(msg, "PIN and confirm PIN do not match.", "err");
        return;
      }
      if (enabled && !pin && !state.settings?.has_pin) {
        setFormMsg(msg, "Enter a PIN to enable the lock.", "err");
        return;
      }
      const payload = {
        low_stock_threshold: Number(document.getElementById("setThreshold")?.value || 3),
        access_lock_enabled: enabled,
      };
      if (pin) payload.access_pin = pin;
      try {
        const res = await fetch("/api/settings", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          setFormMsg(msg, data.detail || "Save failed", "err");
          return;
        }
        state.settings = data;
        setFormMsg(msg, "Settings saved.", "ok");
        showToast("Settings saved", "ok");
        document.getElementById("setPin").value = "";
        document.getElementById("setPin2").value = "";
        loadSettingsForm();
        loadStats();
        loadLowStock();
      } catch {
        setFormMsg(msg, "Network error", "err");
      }
    });
  }
  const btnClearPin = document.getElementById("btnClearPin");
  if (btnClearPin) {
    btnClearPin.addEventListener("click", async () => {
      try {
        const res = await fetch("/api/settings", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ clear_pin: true, access_lock_enabled: false }),
        });
        if (res.ok) {
          state.settings = await res.json();
          showToast("Access lock turned off", "ok");
          setUnlocked(true);
          loadSettingsForm();
        }
      } catch (_) {}
    });
  }

  // ---------- tools: matrix, adjust, report, labels ----------
  const btnLoadMatrix = document.getElementById("btnLoadMatrix");
  if (btnLoadMatrix) btnLoadMatrix.addEventListener("click", loadMatrix);
  const matrixArticle = document.getElementById("matrixArticle");
  if (matrixArticle) {
    matrixArticle.addEventListener("change", () => {
      if (matrixArticle.value) loadMatrix();
    });
  }

  // Adjustment form — simple scan arm
  const adjBarcode = document.getElementById("adjBarcode");
  const adjPreview = document.getElementById("adjPreview");
  const btnScanAdj = document.getElementById("btnScanAdj");
  if (btnScanAdj && adjBarcode) {
    btnScanAdj.addEventListener("click", () => {
      adjBarcode.value = "";
      adjBarcode.classList.add("scan-armed");
      btnScanAdj.classList.add("is-armed");
      btnScanAdj.textContent = "Ready…";
      if (adjPreview) {
        adjPreview.className = "sku-preview muted";
        adjPreview.textContent = "Waiting for scan…";
      }
      adjBarcode.focus();
    });
    adjBarcode.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        previewBarcode(adjBarcode, adjPreview);
        adjBarcode.classList.remove("scan-armed");
        btnScanAdj.classList.remove("is-armed");
        btnScanAdj.textContent = "Scan barcode";
      }
    });
    adjBarcode.addEventListener("input", () => {
      adjBarcode.value = adjBarcode.value.toUpperCase();
      schedulePreview(adjBarcode, adjPreview, "adj");
    });
  }

  const formAdjust = document.getElementById("formAdjust");
  if (formAdjust) {
    formAdjust.addEventListener("submit", async (e) => {
      e.preventDefault();
      const msg = document.getElementById("adjMsg");
      const payload = {
        barcode: document.getElementById("adjBarcode").value.trim().toUpperCase(),
        quantity: Number(document.getElementById("adjQty").value),
        direction: document.getElementById("adjDirection").value,
        movement_date: document.getElementById("adjDate").value || today,
        note: document.getElementById("adjNote").value.trim() || null,
      };
      try {
        const res = await fetch("/api/stock/adjust", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          const detail = data.detail || "Adjustment failed";
          const text = typeof detail === "string" ? detail : JSON.stringify(detail);
          setFormMsg(msg, text, "err");
          showToast(text, "err");
          return;
        }
        setFormMsg(msg, data.message, "ok");
        showToast(data.message, "ok");
        document.getElementById("adjQty").value = "1";
        document.getElementById("adjNote").value = "";
        previewBarcode(adjBarcode, adjPreview);
        loadStats();
        if (matrixArticle?.value) loadMatrix();
      } catch {
        setFormMsg(msg, "Network error", "err");
      }
    });
  }

  const btnSalesReport = document.getElementById("btnSalesReport");
  if (btnSalesReport) {
    btnSalesReport.addEventListener("click", () => {
      const from = document.getElementById("reportFrom")?.value;
      const to = document.getElementById("reportTo")?.value;
      if (!from || !to) {
        showToast("Select from and to dates", "err");
        return;
      }
      window.location.href = `/api/reports/sales.xlsx?from=${encodeURIComponent(from)}&to=${encodeURIComponent(to)}`;
    });
  }

  const labelArticle = document.getElementById("labelArticle");
  if (labelArticle) {
    labelArticle.addEventListener("change", loadLabelFiltersForArticle);
  }

  const btnPrintLabels = document.getElementById("btnPrintLabels");
  if (btnPrintLabels) {
    btnPrintLabels.addEventListener("click", () => {
      const art = document.getElementById("labelArticle")?.value;
      if (!art) {
        showToast("Select an article", "err");
        return;
      }
      const colour = document.getElementById("labelColour")?.value || "";
      const size = document.getElementById("labelSize")?.value || "";
      const copies = document.getElementById("labelCopies")?.value || "1";
      const qs = new URLSearchParams();
      qs.set("article", art);
      if (colour) qs.set("colour", colour);
      if (size) qs.set("size", size);
      if (copies && copies !== "1") qs.set("copies", copies);
      window.open(
        `/print/labels?${qs.toString()}`,
        "_blank",
        "noopener,width=980,height=800"
      );
    });
  }

  // ---------- size-run stock in ----------
  async function loadRunColours() {
    const art = document.getElementById("runArticle")?.value;
    const colourSel = document.getElementById("runColour");
    const grid = document.getElementById("runSizeGrid");
    if (!colourSel) return;
    colourSel.innerHTML = '<option value="">Select colour…</option>';
    if (grid) grid.innerHTML = '<p class="muted">Select article and colour to enter quantities per size.</p>';
    if (!art) return;
    try {
      const res = await fetch(`/api/matrix?article=${encodeURIComponent(art)}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed");
      (data.colours || []).forEach((c) => {
        const opt = document.createElement("option");
        opt.value = c;
        opt.textContent = c;
        colourSel.appendChild(opt);
      });
      colourSel.dataset.sizes = JSON.stringify(data.sizes || []);
    } catch (e) {
      showToast(e.message || "Could not load colours", "err");
    }
  }

  function renderRunSizeInputs(sizes) {
    const grid = document.getElementById("runSizeGrid");
    if (!grid) return;
    if (!sizes?.length) {
      grid.innerHTML = '<p class="muted">No sizes found.</p>';
      return;
    }
    grid.innerHTML = sizes
      .map(
        (s) => `
      <label>
        <span>Size ${s}</span>
        <input type="number" min="0" value="0" data-run-size="${s}" class="run-qty" />
      </label>`
      )
      .join("");
  }

  const runArticle = document.getElementById("runArticle");
  if (runArticle) runArticle.addEventListener("change", loadRunColours);
  const runColour = document.getElementById("runColour");
  if (runColour) {
    runColour.addEventListener("change", () => {
      if (!runColour.value) {
        renderRunSizeInputs([]);
        return;
      }
      const sizeList = JSON.parse(runColour.dataset.sizes || "[]");
      renderRunSizeInputs(sizeList);
    });
  }

  document.getElementById("btnFillUniform")?.addEventListener("click", () => {
    const u = Number(document.getElementById("runUniform")?.value || 0);
    document.querySelectorAll(".run-qty").forEach((inp) => {
      inp.value = String(u);
    });
  });

  document.getElementById("btnSizeRunIn")?.addEventListener("click", async () => {
    const msg = document.getElementById("runMsg");
    const article = document.getElementById("runArticle")?.value;
    const colour = document.getElementById("runColour")?.value;
    const movement_date = document.getElementById("runDate")?.value || today;
    const sizes = [...document.querySelectorAll(".run-qty")].map((inp) => ({
      size: Number(inp.dataset.runSize),
      quantity: Number(inp.value || 0),
    }));
    if (!article || !colour) {
      setFormMsg(msg, "Select article and colour.", "err");
      return;
    }
    try {
      const res = await fetch("/api/stock/bulk-in", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ article, colour, movement_date, sizes }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const detail = data.detail || "Size-run failed";
        setFormMsg(msg, typeof detail === "string" ? detail : JSON.stringify(detail), "err");
        return;
      }
      setFormMsg(msg, data.message, "ok");
      showToast(data.message, "ok");
      loadTypeHistory("production", els.inHistoryBody);
      loadStats();
    } catch {
      setFormMsg(msg, "Network error", "err");
    }
  });

  // ---------- sales return ----------
  const retBarcode = document.getElementById("retBarcode");
  const retPreview = document.getElementById("retPreview");
  const btnScanRet = document.getElementById("btnScanRet");
  if (btnScanRet && retBarcode) {
    btnScanRet.addEventListener("click", () => {
      retBarcode.value = "";
      retBarcode.classList.add("scan-armed");
      btnScanRet.classList.add("is-armed");
      btnScanRet.textContent = "Ready…";
      retBarcode.focus();
    });
    retBarcode.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        previewBarcode(retBarcode, retPreview);
        retBarcode.classList.remove("scan-armed");
        btnScanRet.classList.remove("is-armed");
        btnScanRet.textContent = "Scan barcode";
      }
    });
    retBarcode.addEventListener("input", () => {
      retBarcode.value = retBarcode.value.toUpperCase();
      schedulePreview(retBarcode, retPreview, "ret");
    });
  }

  document.getElementById("formReturn")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const msg = document.getElementById("retMsg");
    const payload = {
      barcode: document.getElementById("retBarcode").value.trim().toUpperCase(),
      quantity: Number(document.getElementById("retQty").value),
      movement_date: document.getElementById("retDate").value || today,
      note: document.getElementById("retNote").value.trim() || null,
    };
    try {
      const res = await fetch("/api/stock/return", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        const detail = data.detail || "Return failed";
        setFormMsg(msg, typeof detail === "string" ? detail : JSON.stringify(detail), "err");
        return;
      }
      setFormMsg(msg, data.message, "ok");
      showToast(data.message, "ok");
      document.getElementById("retQty").value = "1";
      document.getElementById("retNote").value = "";
      previewBarcode(retBarcode, retPreview);
      loadStats();
      loadTypeHistory("sale", els.saleHistoryBody);
    } catch {
      setFormMsg(msg, "Network error", "err");
    }
  });

  // ---------- edit SKU modal ----------
  const editModal = document.getElementById("editModal");
  let editBarcode = "";

  async function openEditSku(barcode) {
    editBarcode = barcode;
    const msg = document.getElementById("editMsg");
    setFormMsg(msg, "", "");
    try {
      const res = await fetch(`/api/products/${encodeURIComponent(barcode)}`);
      const p = await res.json();
      if (!res.ok) throw new Error(p.detail || "Not found");
      document.getElementById("editBarcodeLabel").textContent =
        `${p.barcode} · ${p.article} · ${p.colour} · Size ${p.size}`;
      document.getElementById("editMrp").value = p.mrp;
      document.getElementById("editLeather").value = p.leather;
      document.getElementById("editApplyArticle").checked = false;
      document.getElementById("editApplyArticle").dataset.article = p.article;
      if (editModal) editModal.hidden = false;
    } catch (e) {
      showToast(e.message || "Could not load SKU", "err");
    }
  }

  document.getElementById("btnCloseEdit")?.addEventListener("click", () => {
    if (editModal) editModal.hidden = true;
  });
  editModal?.addEventListener("click", (e) => {
    if (e.target === editModal) editModal.hidden = true;
  });

  document.getElementById("btnSaveEdit")?.addEventListener("click", async () => {
    const msg = document.getElementById("editMsg");
    const mrp = Number(document.getElementById("editMrp").value);
    const leather = document.getElementById("editLeather").value.trim();
    const applyAll = document.getElementById("editApplyArticle").checked;
    const article = document.getElementById("editApplyArticle").dataset.article;
    try {
      if (applyAll && article) {
        const res = await fetch(`/api/articles/${encodeURIComponent(article)}/mrp`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ mrp }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.detail || "Update failed");
        // also update leather on this SKU if changed
        await fetch(`/api/products/${encodeURIComponent(editBarcode)}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ leather }),
        });
        setFormMsg(msg, data.message || "Updated", "ok");
        showToast(data.message || "Updated", "ok");
      } else {
        const res = await fetch(`/api/products/${encodeURIComponent(editBarcode)}`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ mrp, leather }),
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.detail || "Update failed");
        setFormMsg(msg, "SKU updated.", "ok");
        showToast("SKU updated", "ok");
      }
      loadProducts();
      loadStats();
      setTimeout(() => {
        if (editModal) editModal.hidden = true;
      }, 600);
    } catch (e) {
      setFormMsg(msg, e.message || "Save failed", "err");
    }
  });

  document.body.addEventListener("click", (e) => {
    const editBtn = e.target.closest("[data-edit-sku]");
    if (editBtn) {
      openEditSku(editBtn.getAttribute("data-edit-sku"));
    }
  });

  // ---------- global search ----------
  const globalSearch = document.getElementById("globalSearch");
  const globalResults = document.getElementById("globalSearchResults");
  let gsTimer = null;

  async function runGlobalSearch() {
    const q = globalSearch?.value.trim() || "";
    if (!globalResults) return;
    if (q.length < 1) {
      globalResults.hidden = true;
      globalResults.innerHTML = "";
      return;
    }
    try {
      const res = await fetch(`/api/products?q=${encodeURIComponent(q)}&page_size=12`);
      const data = await res.json();
      if (!data.items?.length) {
        globalResults.innerHTML = `<div class="gs-item"><span class="meta">No matches</span></div>`;
        globalResults.hidden = false;
        return;
      }
      globalResults.innerHTML = data.items
        .map(
          (p) => `
        <button type="button" class="gs-item" data-gs-barcode="${escapeHtml(p.barcode)}">
          <span>
            <div class="bc">${escapeHtml(p.barcode)}</div>
            <div class="meta">${escapeHtml(p.article)} · ${escapeHtml(p.colour)} · ${p.size}</div>
          </span>
          <span class="meta">Stock ${p.stock}</span>
        </button>`
        )
        .join("");
      globalResults.hidden = false;
    } catch {
      globalResults.hidden = true;
    }
  }

  if (globalSearch) {
    globalSearch.addEventListener("input", () => {
      clearTimeout(gsTimer);
      gsTimer = setTimeout(runGlobalSearch, 250);
    });
    globalSearch.addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        runGlobalSearch();
      }
      if (e.key === "Escape") {
        globalResults.hidden = true;
      }
    });
  }
  if (globalResults) {
    globalResults.addEventListener("click", (e) => {
      const item = e.target.closest("[data-gs-barcode]");
      if (!item) return;
      const code = item.getAttribute("data-gs-barcode");
      globalResults.hidden = true;
      if (globalSearch) globalSearch.value = code;
      // Jump to catalogue filtered by barcode search
      showPage("catalogue");
      if (els.search) {
        els.search.value = code;
        state.pageNum = 1;
        loadProducts();
      }
    });
  }
  document.addEventListener("click", (e) => {
    if (
      globalResults &&
      !globalResults.hidden &&
      !e.target.closest("#globalSearchBar")
    ) {
      globalResults.hidden = true;
    }
  });

  // ---------- boot ----------
  (async () => {
    const ok = await enforceLock();
    await checkHealth();
    await loadStats();
    if (!ok) return;
    await loadLowStock();
    showPage("dashboard");
  })();
})();
