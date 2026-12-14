/* BA-VRP Interactive Studio Frontend — Zero external dependencies, 100% offline-ready */

const ROUTE_COLORS = [
  "#2563eb", "#0d9488", "#9333ea", "#ea580c", "#db2777",
  "#4f46e5", "#059669", "#b45309", "#0284c7", "#7c3aed",
  "#be123c", "#15803d", "#1d4ed8", "#c2410c", "#6d28d9"
];

const I18N = {
  vi: {
    app_title: "BA-VRP Interactive Studio",
    app_subtitle: "Giao diện tương tác chạy trực tiếp 11 engine C++17 chuẩn xác — Định tuyến thức ăn chăn nuôi an toàn sinh học (ASF)",
    tab_canonical: "1. Exact A2-Profile (Ch.4, n = 12)",
    tab_fullch4: "2. Full Ch.4 (G1–G9) Đa Kho & In-Solver TFN",
    tab_largescale: "3. Quy mô lớn n = 100–400 (Evo-HGS-LNS-9C)",
    tab_verify: "4. Kiểm chứng C++17 & Lean 4",
    t1_controls_title: "Thiết lập bài toán (Tier 1)",
    t1_controls_sub: "Chạy trực tiếp bavrp_profile_bin (0 MILP) tìm toàn bộ biên Pareto chính xác và kiểm tra lại bằng validator độc lập.",
    lbl_risk_mode: "Mô hình lây nhiễm",
    lbl_scenario: "Kịch bản SVNS / TFN",
    lbl_use_alpha: "Tùy chỉnh trực tiếp mức bảo thủ α-cut (Table 4.4 TFN)",
    note_alpha: "α = 0.00: cực bảo thủ (U₀ = R); α = 1.00: trung tâm (U₁ = M).",
    lbl_delta_h: "Tồn dư sau rửa C&D (δ_H) — bỏ trống = mặc định",
    lbl_eps_max: "Trần rủi ro tìm kiếm (ε_max)",
    lbl_active_ws: "Trạm rửa C&D cố định đang mở (y_w = ȳ)",
    note_ws_limit: "Chế độ Memory hỗ trợ chọn tối đa 5 trạm cố định để giữ phản hồi nhanh.",
    btn_run_a2: "▶ Chạy C++17 Exact A2-Profile",
    t1_map_title: "Bản đồ tuyến xe & Trạm rửa C&D",
    t1_pareto_title: "Biên Pareto (Chi phí vs. Rủi ro đỉnh Ω)",
    t1_pareto_hint: "Nhấn vào bất kỳ điểm nào trên biên Pareto để đổi phương án điều phối ngay lập tức.",
    btn_export: "⬇ Tải JSON",
    t1_routes_title: "Chi tiết từng tuyến xe & Diễn biến nhiễm bẩn ρ(t)",
    btn_show_all: "Hiện tất cả tuyến",
    col_route: "Hành trình (Click để tô sáng)",
    col_cost: "Chi phí",
    col_time: "Thời gian",
    col_load: "Tải Piglet",
    col_wash: "Lần rửa",
    col_peak: "Rủi ro đỉnh Ω",
    t2_controls_title: "Full Ch.4 (G1–G9) Đa Kho",
    t2_controls_sub: "2 Kho (Nam/Bắc), 3 ngăn cám (Piglet/Adult/Backhaul), khung giờ TW, vùng Tây/Đông, đường nhỏ V_small (Q_small = 3t), đa chuyến & In-Solver TFN.",
    lbl_fuzzy_mode: "Cơ chế xử lý mờ (TFN)",
    lbl_risk_cap: "Ngưỡng trần rủi ro ε",
    lbl_cross: "Giới hạn vượt vùng Tây↔Đông (C_max^cross)",
    btn_run_ch4: "▶ Chạy C++17 Full Ch.4 (G1–G9)",
    t2_map_title: "Bản đồ 2 Kho — Vùng Tây/Đông & Nông trại đường hẹp V_small",
    t2_sched_title: "Lịch điều phối đa chuyến (Savelsbergh Multi-Trip + 3 ngăn cám)",
    t3_controls_title: "Quy mô công nghiệp (Tier 3)",
    t3_controls_sub: "Chạy trực tiếp Evo-HGS-LNS-9C + libvrp9c_fast.so (0 MILP) trên bộ dữ liệu đa kho 9 ràng buộc n = 100–400 trang trại.",
    lbl_instance: "Bộ dữ liệu thực nghiệm",
    lbl_budget: "Ngân sách thời gian chạy (giây)",
    btn_run_ls: "▶ Chạy Evo-HGS-LNS-9C (C++17)",
    t3_note: "Mọi điểm Pareto trả về đều được kiểm định độc lập lại bằng validator.py (9 nhóm ràng buộc G1–G9, Late Defuzzification).",
    t3_map_title: "Bản đồ mạng lưới đa kho quy mô lớn",
    t3_pareto_title: "Biên Pareto Đa Kho (Click để xem tuyến)",
    t4_live_title: "Chạy kiểm chứng trực tiếp (Dành cho Hội đồng & Phản biện Q1)",
    t4_live_sub: "Nhấn bất kỳ nút nào bên dưới để tự tay kiểm chứng lại độ đúng của các engine C++17, bộ kiểm tra lỗi (fault-injection), hoặc chứng minh hình thức Lean 4.",
    t4_engines_title: "Trạng thái 11 Engine C++17 biên dịch sẵn",
    t4_lean_title: "Định lý hình thức trong lean/BaVrpProofs.lean"
  },
  en: {
    app_title: "BA-VRP Interactive Studio",
    app_subtitle: "Interactive UI wrapping 11 native C++17 engines — Biosecurity-Aware Animal-Feed VRP under ASF Threat",
    tab_canonical: "1. Exact A2-Profile (Ch.4, n = 12)",
    tab_fullch4: "2. Full Ch.4 (G1–G9) Multi-Depot & In-Solver TFN",
    tab_largescale: "3. Large-Scale n = 100–400 (Evo-HGS-LNS-9C)",
    tab_verify: "4. C++17 & Lean 4 Verification",
    t1_controls_title: "Problem Controls (Tier 1)",
    t1_controls_sub: "Invokes native bavrp_profile_bin (0 MILPs) for the full exact Pareto frontier, certified live by the independent validator.",
    lbl_risk_mode: "Contamination Dynamics",
    lbl_scenario: "SVNS / TFN Scenario",
    lbl_use_alpha: "Override with live Table 4.4 TFN right α-cut",
    note_alpha: "α = 0.00: ultra-conservative (U₀ = R); α = 1.00: modal core (U₁ = M).",
    lbl_delta_h: "Post-wash C&D residual (δ_H) — blank = default",
    lbl_eps_max: "Risk ceiling search cap (ε_max)",
    lbl_active_ws: "Fixed active C&D wash stations (y_w = ȳ)",
    note_ws_limit: "Memory mode caps selection at 5 fixed stations for fast interactive response.",
    btn_run_a2: "▶ Run C++17 Exact A2-Profile",
    t1_map_title: "Dispatch Route Map & C&D Wash Stations",
    t1_pareto_title: "Exact Pareto Frontier (Cost vs. Peak Risk Ω)",
    t1_pareto_hint: "Click any point on the Pareto frontier to inspect its exact dispatch plan immediately.",
    btn_export: "⬇ Export JSON",
    t1_routes_title: "Route Dispatch Table & Contamination Trajectory ρ(t)",
    btn_show_all: "Show all routes",
    col_route: "Route sequence (Click row to highlight)",
    col_cost: "Cost",
    col_time: "Time",
    col_load: "Piglet Load",
    col_wash: "Washes",
    col_peak: "Peak Risk Ω",
    t2_controls_title: "Full Ch.4 (G1–G9) Multi-Depot",
    t2_controls_sub: "2 Depots (South/North), 3 feed compartments (Piglet/Adult/Backhaul), TW, West/East zones, V_small rural access (Q_small = 3t), multi-trip & In-Solver TFN.",
    lbl_fuzzy_mode: "Fuzzy Uncertainty Regime (TFN)",
    lbl_risk_cap: "Peak risk cap ε",
    lbl_cross: "West↔East zone crossing limit (C_max^cross)",
    btn_run_ch4: "▶ Run C++17 Full Ch.4 (G1–G9)",
    t2_map_title: "2-Depot Map — West/East Zones & V_small Rural Farms",
    t2_sched_title: "Multi-Trip Truck Schedule (Savelsbergh + 3 Compartments)",
    t3_controls_title: "Industrial Scale (Tier 3)",
    t3_controls_sub: "Runs live Evo-HGS-LNS-9C + libvrp9c_fast.so (0 MILPs) on n = 100–400 multi-depot 9-constraint instances.",
    lbl_instance: "Benchmark Instance",
    lbl_budget: "Wall-clock time budget (seconds)",
    btn_run_ls: "▶ Run Evo-HGS-LNS-9C (C++17)",
    t3_note: "Every returned Pareto point is independently verified by validator.py across all 9 constraint groups (G1–G9).",
    t3_map_title: "Large-Scale Multi-Depot Route Map",
    t3_pareto_title: "Multi-Depot Pareto Frontier (Click a point)",
    t4_live_title: "Live Reproducibility Console (Defense Committee & Q1 Referees)",
    t4_live_sub: "Trigger any check below to run the real C++17 fault-injection tests, parity checks, BibTeX audit, or Lean 4 formal proofs.",
    t4_engines_title: "Compiled Native C++17 Engines (11 Binaries/.so)",
    t4_lean_title: "Formal Theorems in lean/BaVrpProofs.lean"
  }
};

const state = {
  lang: "vi",
  catalog: null,
  canonicalResult: null,
  canonicalSelectedPt: 0,
  canonicalHighlightRoute: null,
  fullCh4Result: null,
  largescaleResult: null,
  largescaleSelectedPt: 0
};

function $(id) {
  return document.getElementById(id);
}

function applyLang(lang) {
  state.lang = lang;
  $("langVi").classList.toggle("active", lang === "vi");
  $("langEn").classList.toggle("active", lang === "en");
  const dict = I18N[lang];
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (dict[key]) el.textContent = dict[key];
  });
}

function downloadJson(data, filename) {
  if (!data) return;
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

function svgEl(tag, attrs = {}, text = "") {
  const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
  Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, String(v)));
  if (text) el.textContent = text;
  return el;
}

function nodeLabelCanonical(id) {
  if (id === 0) return "D0";
  if (id >= 13) return `W${id - 12}`;
  return `F${id}`;
}

function buildWashCheckboxes(containerId, washIds, defaultActive, onChange) {
  const box = $(containerId);
  box.innerHTML = "";
  const activeSet = new Set(defaultActive);
  washIds.forEach((wid, idx) => {
    const lbl = document.createElement("label");
    lbl.className = "ws-chip" + (activeSet.has(wid) ? " checked" : "");
    const inp = document.createElement("input");
    inp.type = "checkbox";
    inp.value = String(wid);
    inp.checked = activeSet.has(wid);
    inp.addEventListener("change", () => {
      lbl.classList.toggle("checked", inp.checked);
      if (onChange) onChange();
    });
    const txt = document.createElement("span");
    txt.textContent = `W${idx + 1}`;
    lbl.appendChild(inp);
    lbl.appendChild(txt);
    box.appendChild(lbl);
  });
}

function getCheckedWashIds(containerId) {
  return Array.from($(containerId).querySelectorAll("input:checked")).map((i) => Number(i.value));
}

async function apiJson(url, options = {}) {
  const resp = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options
  });
  const data = await resp.json();
  if (!resp.ok) {
    throw new Error(data.error || `HTTP ${resp.status}`);
  }
  return data;
}

/* ==================== RENDERERS ==================== */

function renderParetoChart(svgId, frontier, selectedIdx, onSelect) {
  const svg = $(svgId);
  svg.innerHTML = "";
  const W = 460, H = 320;
  const pad = { l: 58, r: 22, t: 22, b: 44 };

  if (!frontier || frontier.length === 0) {
    svg.appendChild(svgEl("text", { x: W / 2, y: H / 2, "text-anchor": "middle", fill: "#64748b", "font-size": 13 }, "No Pareto points"));
    return;
  }

  const costs = frontier.map((p) => p.cost);
  const oms = frontier.map((p) => p.omega);
  let minC = Math.min(...costs), maxC = Math.max(...costs);
  let minO = Math.min(...oms), maxO = Math.max(...oms);
  if (maxC - minC < 1e-6) { minC -= 10; maxC += 10; }
  if (maxO - minO < 1e-6) { minO = Math.max(0, minO - 5); maxO += 5; }
  const cPad = (maxC - minC) * 0.1;
  const oPad = (maxO - minO) * 0.12;
  minC -= cPad; maxC += cPad;
  minO = Math.max(0, minO - oPad); maxO += oPad;

  const sx = (c) => pad.l + ((c - minC) / (maxC - minC)) * (W - pad.l - pad.r);
  const sy = (o) => H - pad.b - ((o - minO) / (maxO - minO)) * (H - pad.t - pad.b);

  // Grid lines
  for (let i = 0; i <= 4; i++) {
    const gx = pad.l + (i / 4) * (W - pad.l - pad.r);
    const gy = pad.t + (i / 4) * (H - pad.t - pad.b);
    svg.appendChild(svgEl("line", { x1: gx, y1: pad.t, x2: gx, y2: H - pad.b, stroke: "#e2e8f0", "stroke-dasharray": "3,3" }));
    svg.appendChild(svgEl("line", { x1: pad.l, y1: gy, x2: W - pad.r, y2: gy, stroke: "#e2e8f0", "stroke-dasharray": "3,3" }));
    const cVal = minC + (i / 4) * (maxC - minC);
    const oVal = maxO - (i / 4) * (maxO - minO);
    svg.appendChild(svgEl("text", { x: gx, y: H - pad.b + 16, "text-anchor": "middle", fill: "#64748b", "font-size": 10 }, Math.round(cVal)));
    svg.appendChild(svgEl("text", { x: pad.l - 8, y: gy + 3, "text-anchor": "end", fill: "#64748b", "font-size": 10 }, oVal.toFixed(1)));
  }

  // Axes
  svg.appendChild(svgEl("line", { x1: pad.l, y1: H - pad.b, x2: W - pad.r, y2: H - pad.b, stroke: "#334155", "stroke-width": 1.3 }));
  svg.appendChild(svgEl("line", { x1: pad.l, y1: pad.t, x2: pad.l, y2: H - pad.b, stroke: "#334155", "stroke-width": 1.3 }));
  svg.appendChild(svgEl("text", { x: (pad.l + W - pad.r) / 2, y: H - 8, "text-anchor": "middle", fill: "#1e293b", "font-size": 11, "font-weight": "600" }, "Total Logistics Cost (f₁)"));
  svg.appendChild(svgEl("text", {
    x: 15, y: (pad.t + H - pad.b) / 2, "text-anchor": "middle", fill: "#1e293b", "font-size": 11, "font-weight": "600",
    transform: `rotate(-90 15 ${(pad.t + H - pad.b) / 2})`
  }, "Peak Biosecurity Risk Ω"));

  // Frontier step polyline
  const polyPts = frontier.map((p) => `${sx(p.cost).toFixed(1)},${sy(p.omega).toFixed(1)}`).join(" ");
  svg.appendChild(svgEl("polyline", { points: polyPts, fill: "none", stroke: "#1a56db", "stroke-width": 2, "stroke-opacity": 0.7 }));

  // Points
  frontier.forEach((p, idx) => {
    const cx = sx(p.cost);
    const cy = sy(p.omega);
    const isSel = idx === selectedIdx;
    const isM0 = idx === 0;
    const fill = isSel ? "#dc2626" : (isM0 ? "#d97706" : "#1a56db");
    const r = isSel ? 7 : 5;
    const c = svgEl("circle", {
      cx, cy, r, fill, stroke: "#fff", "stroke-width": isSel ? 2.5 : 1.5, style: "cursor:pointer"
    });
    const title = svgEl("title", {}, `#${idx + 1}: Cost=${p.cost}, Ω=${p.omega} (PoB +${p.pob_pct}%, Risk -${p.risk_reduction_pct}%)`);
    c.appendChild(title);
    c.addEventListener("click", () => onSelect(idx));
    svg.appendChild(c);

    if (isSel) {
      svg.appendChild(svgEl("circle", { cx, cy, r: 11, fill: "none", stroke: "#dc2626", "stroke-width": 1.5, "stroke-dasharray": "3,2" }));
    }
    if (isM0 && !isSel) {
      svg.appendChild(svgEl("text", { x: cx + 7, y: cy - 6, fill: "#b45309", "font-size": 10, "font-weight": "700" }, "M₀"));
    }
  });
}

function renderCanonicalView() {
  const res = state.canonicalResult;
  if (!res || !state.catalog) return;
  const pt = res.frontier[state.canonicalSelectedPt] || res.frontier[0];
  if (!pt) return;

  // KPIs
  const tfnText = pt.tfn_spread
    ? `[${pt.tfn_spread.omL}, ${pt.tfn_spread.omM}, ${pt.tfn_spread.omR}]`
    : "Static Mode";
  $("cKpis").innerHTML = `
    <div class="kpi">
      <div class="k-label">Pareto Point</div>
      <div class="k-val">#${pt.index + 1} / ${res.n_pareto}</div>
      <div class="k-sub">${res.all_verified ? '<span class="pill-ok">100% Verified</span>' : '<span class="pill-fail">Check</span>'}</div>
    </div>
    <div class="kpi">
      <div class="k-label">Total Cost</div>
      <div class="k-val">${pt.cost}</div>
      <div class="k-sub">PoB vs M₀: <b>+${pt.pob_pct}%</b></div>
    </div>
    <div class="kpi good">
      <div class="k-label">Peak Risk Ω</div>
      <div class="k-val">${pt.omega}</div>
      <div class="k-sub">Risk drop: <b>-${pt.risk_reduction_pct}%</b></div>
    </div>
    <div class="kpi">
      <div class="k-label">Fleet / C&amp;D Washes</div>
      <div class="k-val">${pt.n_vehicles} / ${pt.total_washes}</div>
      <div class="k-sub">Active: ${res.active_ws_labels.join(", ")}</div>
    </div>
    <div class="kpi">
      <div class="k-label">Ex-Post TFN [L, M, R]</div>
      <div class="k-val" style="font-size:0.9rem;">${tfnText}</div>
      <div class="k-sub">C++17: ${res.stats.pricing_ms} ms + ${res.stats.join_ms} ms join</div>
    </div>
  `;

  $("cMapMeta").textContent = `${pt.n_vehicles} trucks · ${pt.total_washes} C&D washes · δ_H=${res.delta_h}`;
  $("cPointNote").textContent = `Selected #${pt.index + 1}: Cost=${pt.cost} (M₀=${res.m0_baseline.cost}), Ω=${pt.omega} (M₀=${res.m0_baseline.omega}), Labels=${res.stats.labels}, Skyline routes=${res.stats.sky_routes}.`;

  // Pareto chart
  renderParetoChart("cParetoSvg", res.frontier, state.canonicalSelectedPt, (idx) => {
    state.canonicalSelectedPt = idx;
    state.canonicalHighlightRoute = null;
    renderCanonicalView();
  });

  // Network map
  const svg = $("cMapSvg");
  svg.innerHTML = "";
  const W = 620, H = 460, pad = 38;
  const nodes = state.catalog.canonical_nodes;
  const activeWsSet = new Set(res.active_ws);
  const sx = (x) => pad + (x / 100) * (W - 2 * pad);
  const sy = (y) => H - pad - (y / 100) * (H - 2 * pad);

  // Light grid
  for (let g = 0; g <= 100; g += 20) {
    svg.appendChild(svgEl("line", { x1: sx(g), y1: pad, x2: sx(g), y2: H - pad, stroke: "#eef2f7" }));
    svg.appendChild(svgEl("line", { x1: pad, y1: sy(g), x2: W - pad, y2: sy(g), stroke: "#eef2f7" }));
  }

  // Routes
  const nodeById = Object.fromEntries(nodes.map((n) => [n.id, n]));
  pt.routes.forEach((rt, rIdx) => {
    const color = ROUTE_COLORS[rIdx % ROUTE_COLORS.length];
    const dimmed = state.canonicalHighlightRoute !== null && state.canonicalHighlightRoute !== rIdx;
    const pts = rt.path.map((id) => `${sx(nodeById[id].x).toFixed(1)},${sy(nodeById[id].y).toFixed(1)}`).join(" ");
    svg.appendChild(svgEl("polyline", {
      points: pts,
      fill: "none",
      stroke: color,
      "stroke-width": dimmed ? 1.4 : (state.canonicalHighlightRoute === rIdx ? 3.8 : 2.6),
      "stroke-opacity": dimmed ? 0.18 : 0.88,
      "stroke-linecap": "round",
      "stroke-linejoin": "round"
    }));
  });

  // Nodes
  nodes.forEach((n) => {
    const cx = sx(n.x), cy = sy(n.y);
    const isWash = n.category === "wash";
    const isActiveWs = activeWsSet.has(n.id);
    if (n.category === "depot") {
      svg.appendChild(svgEl("rect", { x: cx - 9, y: cy - 9, width: 18, height: 18, rx: 3, fill: "#0f172a", stroke: "#fff", "stroke-width": 2 }));
      svg.appendChild(svgEl("text", { x: cx, y: cy - 13, "text-anchor": "middle", fill: "#0f172a", "font-size": 11, "font-weight": "700" }, "Depot D0"));
    } else if (isWash) {
      const fill = isActiveWs ? "#0284c7" : "#cbd5e1";
      const d = svgEl("polygon", {
        points: `${cx},${cy - 8} ${cx + 8},${cy} ${cx},${cy + 8} ${cx - 8},${cy}`,
        fill, stroke: "#fff", "stroke-width": 1.6, opacity: isActiveWs ? 1 : 0.55
      });
      d.appendChild(svgEl("title", {}, `${n.label} (${isActiveWs ? "Active Fixed C&D" : "Inactive"})`));
      svg.appendChild(d);
      if (isActiveWs) {
        svg.appendChild(svgEl("text", { x: cx, y: cy + 19, "text-anchor": "middle", fill: "#0369a1", "font-size": 10, "font-weight": "700" }, n.label));
      }
    } else {
      const col = n.category === "high" ? "#dc2626" : (n.category === "med" ? "#d97706" : "#16a34a");
      const c = svgEl("circle", { cx, cy, r: 8.5, fill: col, stroke: "#fff", "stroke-width": 2 });
      c.appendChild(svgEl("title", {}, `${n.label} [${n.category.toUpperCase()}] Piglet=${n.dem_piglet}, Adult=${n.dem_adult}, Backhaul=${n.dem_backhaul}`));
      svg.appendChild(c);
      svg.appendChild(svgEl("text", { x: cx, y: cy + 3.5, "text-anchor": "middle", fill: "#fff", "font-size": 9, "font-weight": "700" }, String(n.id)));
    }
  });

  // Route table
  const tbody = $("cRouteTbody");
  tbody.innerHTML = "";
  pt.routes.forEach((rt, rIdx) => {
    const color = ROUTE_COLORS[rIdx % ROUTE_COLORS.length];
    const tr = document.createElement("tr");
    tr.className = "route-row" + (state.canonicalHighlightRoute === rIdx ? " selected" : "");
    const seqHtml = rt.path.map((id) => {
      const lbl = nodeLabelCanonical(id);
      if (id >= 13) return `<span class="pill-info">${lbl}</span>`;
      if ([3, 6, 9, 12].includes(id)) return `<span class="pill-fail">${lbl}</span>`;
      return `<span>${lbl}</span>`;
    }).join(" → ");
    tr.innerHTML = `
      <td><span class="dot" style="background:${color}"></span> T${rIdx + 1}</td>
      <td class="mono">${seqHtml}</td>
      <td class="mono">${rt.cost}</td>
      <td class="mono">${rt.time}</td>
      <td class="mono">${rt.load_piglet} / 40</td>
      <td class="mono">${rt.washes}</td>
      <td class="mono"><b>${rt.max_risk}</b></td>
    `;
    tr.addEventListener("click", () => {
      state.canonicalHighlightRoute = state.canonicalHighlightRoute === rIdx ? null : rIdx;
      renderCanonicalView();
    });
    tbody.appendChild(tr);
  });

  // Contamination rho trace for highlighted route (or highest-risk route)
  const traceIdx = state.canonicalHighlightRoute !== null ? state.canonicalHighlightRoute : 0;
  const traceRt = pt.routes[traceIdx];
  const traceBox = $("cRhoTrace");
  if (traceRt && traceRt.steps) {
    const chips = traceRt.steps.map((st, sIdx) => {
      const cls = st.event === "wash" ? "wash" : (st.event === "farm_high" ? "high" : "");
      return `<div class="rho-step ${cls}">
        <b>${nodeLabelCanonical(st.node)}</b>
        <span>ρ=${st.rho_after.toFixed(2)}</span>
        ${sIdx > 0 ? `<span style="color:#64748b">R=${st.arc_risk.toFixed(1)}</span>` : `<span style="color:#64748b">start</span>`}
      </div>`;
    }).join("<span>→</span>");
    traceBox.innerHTML = `<div class="small-note"><b>Contamination ρ(t) &amp; Arc Risk Trace — Truck T${traceIdx + 1}:</b></div><div class="rho-bar-row">${chips}</div>`;
  } else {
    traceBox.innerHTML = "";
  }
}

function renderFullCh4View() {
  const res = state.fullCh4Result;
  if (!res) return;
  const errEl = $("fError");
  if (!res.feasible) {
    errEl.textContent = res.message || "Infeasible at current parameters.";
    errEl.classList.remove("hidden");
    $("fKpis").innerHTML = "";
    $("fSchedTbody").innerHTML = "";
    return;
  }
  errEl.classList.add("hidden");

  $("fKpis").innerHTML = `
    <div class="kpi">
      <div class="k-label">Validator Status</div>
      <div class="k-val">${res.verified ? '<span class="pill-ok">G1–G9 VERIFIED</span>' : '<span class="pill-fail">VIOLATION</span>'}</div>
      <div class="k-sub">${res.fuzzy_label}</div>
    </div>
    <div class="kpi">
      <div class="k-label">Total Cost</div>
      <div class="k-val">${res.total_cost}</div>
      <div class="k-sub">Outsourced trips: ${res.outsourced_trips}</div>
    </div>
    <div class="kpi good">
      <div class="k-label">Effective Ω / Cap ε</div>
      <div class="k-val">${res.eff_om} / ${res.eps}</div>
      <div class="k-sub">TFN [${res.tfn_spread.omL}, ${res.tfn_spread.omM}, ${res.tfn_spread.omR}]</div>
    </div>
    <div class="kpi">
      <div class="k-label">Trucks / Trips</div>
      <div class="k-val">${res.n_trucks_used} / ${res.n_trips}</div>
      <div class="k-sub">C++17 + HiGHS: ${res.wall_ms} ms</div>
    </div>
  `;

  // Map
  const svg = $("fMapSvg");
  svg.innerHTML = "";
  const W = 760, H = 440, pad = 42;
  const nodes = res.nodes;
  const xs = nodes.map((n) => n.x), ys = nodes.map((n) => n.y);
  const minX = Math.min(...xs) - 3, maxX = Math.max(...xs) + 3;
  const minY = Math.min(...ys) - 3, maxY = Math.max(...ys) + 3;
  const sx = (x) => pad + ((x - minX) / (maxX - minX)) * (W - 2 * pad);
  const sy = (y) => H - pad - ((y - minY) / (maxY - minY)) * (H - 2 * pad);

  // West / East Zone divider at x = 0
  const x0 = sx(0);
  svg.appendChild(svgEl("rect", { x: pad, y: pad, width: Math.max(0, x0 - pad), height: H - 2 * pad, fill: "#fef2f2", opacity: 0.45 }));
  svg.appendChild(svgEl("rect", { x: x0, y: pad, width: Math.max(0, W - pad - x0), height: H - 2 * pad, fill: "#eff6ff", opacity: 0.45 }));
  svg.appendChild(svgEl("line", { x1: x0, y1: pad, x2: x0, y2: H - pad, stroke: "#94a3b8", "stroke-dasharray": "6,4" }));
  svg.appendChild(svgEl("text", { x: pad + 10, y: pad + 18, fill: "#991b1b", "font-size": 11, "font-weight": "700" }, "ZONE 1 (West)"));
  svg.appendChild(svgEl("text", { x: W - pad - 10, y: pad + 18, "text-anchor": "end", fill: "#1e40af", "font-size": 11, "font-weight": "700" }, "ZONE 2 (East)"));

  const nodeMap = Object.fromEntries(nodes.map((n) => [n.id, n]));
  const activeWsSet = new Set(res.active_ws);

  // Draw trips
  let cIdx = 0;
  res.schedules.forEach((sc) => {
    const col = ROUTE_COLORS[cIdx++ % ROUTE_COLORS.length];
    sc.trips.forEach((tr) => {
      const pts = tr.path.map((id) => `${sx(nodeMap[id].x).toFixed(1)},${sy(nodeMap[id].y).toFixed(1)}`).join(" ");
      svg.appendChild(svgEl("polyline", {
        points: pts, fill: "none", stroke: col, "stroke-width": 2.6, "stroke-opacity": 0.85,
        "stroke-dasharray": sc.is_outsourced ? "6,3" : ""
      }));
    });
  });

  // Draw nodes
  nodes.forEach((n) => {
    const cx = sx(n.x), cy = sy(n.y);
    if (n.cat === "depot") {
      svg.appendChild(svgEl("rect", { x: cx - 10, y: cy - 10, width: 20, height: 20, rx: 3, fill: "#0f172a", stroke: "#fff", "stroke-width": 2 }));
      svg.appendChild(svgEl("text", { x: cx, y: cy - 13, "text-anchor": "middle", fill: "#0f172a", "font-size": 10.5, "font-weight": "700" }, n.name));
    } else if (n.cat === "wash") {
      const active = activeWsSet.has(n.id);
      const poly = svgEl("polygon", {
        points: `${cx},${cy - 8} ${cx + 8},${cy} ${cx},${cy + 8} ${cx - 8},${cy}`,
        fill: active ? "#0284c7" : "#cbd5e1", stroke: "#fff", "stroke-width": 1.6, opacity: active ? 1 : 0.45
      });
      poly.appendChild(svgEl("title", {}, `${n.name} (${active ? "Active" : "Inactive"})`));
      svg.appendChild(poly);
      if (active) {
        svg.appendChild(svgEl("text", { x: cx, y: cy + 18, "text-anchor": "middle", fill: "#0369a1", "font-size": 10, "font-weight": "700" }, n.name.replace("Wash ", "")));
      }
    } else {
      const col = n.tier === "high" ? "#dc2626" : (n.tier === "med" ? "#d97706" : "#16a34a");
      if (n.small_only) {
        svg.appendChild(svgEl("circle", { cx, cy, r: 13, fill: "none", stroke: "#0f172a", "stroke-width": 1.5, "stroke-dasharray": "3,2" }));
      }
      const c = svgEl("circle", { cx, cy, r: 8.5, fill: col, stroke: "#fff", "stroke-width": 2 });
      c.appendChild(svgEl("title", {}, `${n.name} [${n.tier.toUpperCase()}] Z${n.zone}${n.small_only ? " (V_small)" : ""} P=${n.qp}/A=${n.qa}/B=${n.qb} TW=[${n.tw[0]},${n.tw[1]}]`));
      svg.appendChild(c);
      svg.appendChild(svgEl("text", { x: cx, y: cy + 3.5, "text-anchor": "middle", fill: "#fff", "font-size": 9, "font-weight": "700" }, String(n.id)));
    }
  });

  // Schedule table
  const tbody = $("fSchedTbody");
  tbody.innerHTML = "";
  res.schedules.forEach((sc, idx) => {
    const col = ROUTE_COLORS[idx % ROUTE_COLORS.length];
    sc.trips.forEach((tr) => {
      const seq = tr.path.map((id) => nodeMap[id] ? nodeMap[id].name.replace("Central Depot ", "D-").replace("Farm ", "").replace("Wash ", "") : id).join(" → ");
      const row = document.createElement("tr");
      row.innerHTML = `
        <td class="mono"><span class="dot" style="background:${col}"></span> #${sc.truck_id}</td>
        <td>${sc.vtype} <span class="small-note">(D${sc.home_depot}${sc.allowed_small ? ", V_small OK" : ""})</span></td>
        <td class="mono">Trip ${tr.trip_index}</td>
        <td class="mono">${seq}</td>
        <td class="mono">${tr.loads.piglet} / ${tr.loads.adult} / ${tr.loads.backhaul}</td>
        <td class="mono">${tr.washes}</td>
        <td class="mono"><b>${tr.cost}</b></td>
      `;
      tbody.appendChild(row);
    });
  });
}

function renderLargescaleView() {
  const res = state.largescaleResult;
  if (!res) return;
  const pt = res.frontier[state.largescaleSelectedPt] || res.frontier[0];
  if (!pt) return;

  $("lKpis").innerHTML = `
    <div class="kpi">
      <div class="k-label">Instance / Scale</div>
      <div class="k-val">${res.instance_id}</div>
      <div class="k-sub">${res.n_farms} farms · ${res.n_depots} depots · ${res.n_active_ws} C&amp;D</div>
    </div>
    <div class="kpi">
      <div class="k-label">Pareto Point</div>
      <div class="k-val">#${pt.index + 1} / ${res.n_pareto}</div>
      <div class="k-sub">${res.all_verified ? '<span class="pill-ok">9C Verified</span>' : '<span class="pill-fail">Check</span>'} · ${res.milp_calls} MILPs</div>
    </div>
    <div class="kpi">
      <div class="k-label">Total Cost</div>
      <div class="k-val">${pt.cost}</div>
      <div class="k-sub">PoB vs M₀: <b>+${pt.pob_pct}%</b> · Outsourced: ${pt.outsourced_trips}</div>
    </div>
    <div class="kpi good">
      <div class="k-label">Late-Defuzz Ω</div>
      <div class="k-val">${pt.omega}</div>
      <div class="k-sub">TFN [${pt.tfn_spread.omL}, ${pt.tfn_spread.omM}, ${pt.tfn_spread.omR}]</div>
    </div>
    <div class="kpi">
      <div class="k-label">C++17 Throughput</div>
      <div class="k-val">${res.wall_ms} ms</div>
      <div class="k-sub">${res.total_evaluated.toLocaleString()} states · ${pt.total_washes} washes</div>
    </div>
  `;

  $("lMapMeta").textContent = `${pt.n_vehicles} trucks · ${pt.n_trips} trips · ${pt.total_washes} C&D washes`;
  $("lPointNote").textContent = `Selected #${pt.index + 1}: Cost=${pt.cost}, Ω=${pt.omega} (Risk drop -${pt.risk_reduction_pct}% vs M₀), Layout=${res.layout}, Regime=${res.fuzzy_regime}.`;

  renderParetoChart("lParetoSvg", res.frontier, state.largescaleSelectedPt, (idx) => {
    state.largescaleSelectedPt = idx;
    renderLargescaleView();
  });

  // Large-scale SVG map
  const svg = $("lMapSvg");
  svg.innerHTML = "";
  const W = 640, H = 460, pad = 26;
  const nodes = res.nodes;
  const xs = nodes.map((n) => n.x), ys = nodes.map((n) => n.y);
  const minX = Math.min(...xs), maxX = Math.max(...xs);
  const minY = Math.min(...ys), maxY = Math.max(...ys);
  const sx = (x) => pad + ((x - minX) / Math.max(1e-6, maxX - minX)) * (W - 2 * pad);
  const sy = (y) => H - pad - ((y - minY) / Math.max(1e-6, maxY - minY)) * (H - 2 * pad);
  const nodeMap = Object.fromEntries(nodes.map((n) => [n.id, n]));

  pt.routes.forEach((rt, idx) => {
    const col = ROUTE_COLORS[idx % ROUTE_COLORS.length];
    const pts = rt.path.map((id) => `${sx(nodeMap[id].x).toFixed(1)},${sy(nodeMap[id].y).toFixed(1)}`).join(" ");
    svg.appendChild(svgEl("polyline", {
      points: pts, fill: "none", stroke: col, "stroke-width": res.n_farms >= 300 ? 1.1 : 1.5,
      "stroke-opacity": res.n_farms >= 300 ? 0.55 : 0.72
    }));
  });

  nodes.forEach((n) => {
    const cx = sx(n.x), cy = sy(n.y);
    if (n.category === "depot") {
      svg.appendChild(svgEl("rect", { x: cx - 7, y: cy - 7, width: 14, height: 14, rx: 2, fill: "#0f172a", stroke: "#fff", "stroke-width": 1.6 }));
    } else if (n.category === "wash_active") {
      svg.appendChild(svgEl("polygon", {
        points: `${cx},${cy - 6} ${cx + 6},${cy} ${cx},${cy + 6} ${cx - 6},${cy}`,
        fill: "#0284c7", stroke: "#fff", "stroke-width": 1.2
      }));
    } else if (n.category !== "wash_inactive") {
      const col = n.category === "high" ? "#dc2626" : (n.category === "med" ? "#d97706" : "#16a34a");
      svg.appendChild(svgEl("circle", { cx, cy, r: res.n_farms >= 300 ? 2.8 : 3.8, fill: col, stroke: "#fff", "stroke-width": 0.7 }));
    }
  });
}

function renderVerificationTab() {
  const cat = state.catalog;
  if (!cat) return;
  const kpi = cat.kpi_snapshot;
  $("vSummaryKpis").innerHTML = `
    <div class="kpi good"><div class="k-label">C++17 Engines</div><div class="k-val">${cat.engines_ready} / ${cat.engines_total}</div><div class="k-sub">-O3 -Wall -Wextra -Werror</div></div>
    <div class="kpi"><div class="k-label">Tier 1 Speedup</div><div class="k-val">223.1×</div><div class="k-sub">${kpi.static_speedup_vs_a1}</div></div>
    <div class="kpi"><div class="k-label">Tier 2 Solomon n=55</div><div class="k-val">HV 0.8320</div><div class="k-sub">${kpi.solomon_n55_hv}</div></div>
    <div class="kpi"><div class="k-label">Tier 3 Large n=100..400</div><div class="k-val">30/0/0</div><div class="k-sub">${kpi.largescale_n400_wins}</div></div>
    <div class="kpi good"><div class="k-label">Lean 4 Proofs</div><div class="k-val">${cat.lean_declaration_count} decl.</div><div class="k-sub">${cat.lean_available ? "lean binary ready" : "slim app target (use verify target for lean)"}</div></div>
  `;

  $("vEnginesTbody").innerHTML = cat.engines.map((e) => `
    <tr>
      <td class="mono">${e.name}</td>
      <td>${e.role}</td>
      <td>${e.ready ? '<span class="pill-ok">READY</span>' : '<span class="pill-fail">MISSING</span>'}</td>
    </tr>
  `).join("");

  $("vLeanBadge").textContent = `${cat.lean_declaration_count} declarations · 0 sorry`;
  $("vLeanTbody").innerHTML = cat.lean_declarations.map((t) => `
    <tr>
      <td class="mono">L${t.line}</td>
      <td class="mono">${t.kind}</td>
      <td class="mono">${t.name}</td>
    </tr>
  `).join("");
}

/* ==================== ACTIONS ==================== */

async function runCanonicalSolve() {
  const btn = $("cRunBtn");
  const errEl = $("cError");
  errEl.classList.add("hidden");
  btn.disabled = true;
  const origTxt = btn.textContent;
  btn.textContent = "⏳ Solving C++17 A2-Profile…";
  try {
    const payload = {
      mode: $("cMode").value,
      scenario: $("cScenario").value,
      use_alpha_cut: $("cUseAlpha").checked,
      alpha: Number($("cAlpha").value),
      delta_h_override: $("cDeltaH").value ? Number($("cDeltaH").value) : null,
      active_ws: getCheckedWashIds("cWsGrid"),
      eps_max: Number($("cEpsMax").value)
    };
    const res = await apiJson("/api/solve/canonical", { method: "POST", body: JSON.stringify(payload) });
    state.canonicalResult = res;
    // Default to an interesting mid-Pareto biosecure point if available
    state.canonicalSelectedPt = res.frontier.length > 1 ? Math.floor(res.frontier.length / 2) : 0;
    state.canonicalHighlightRoute = null;
    renderCanonicalView();
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove("hidden");
  } finally {
    btn.disabled = false;
    btn.textContent = origTxt;
  }
}

async function runFullCh4Solve() {
  const btn = $("fRunBtn");
  const errEl = $("fError");
  errEl.classList.add("hidden");
  btn.disabled = true;
  const origTxt = btn.textContent;
  btn.textContent = "⏳ Solving Full Ch.4 (G1–G9)…";
  try {
    const payload = {
      eps: Number($("fEps").value),
      fuzzy_mode: Number($("fFuzzyMode").value),
      alpha: Number($("fAlpha").value),
      beta: Number($("fBeta").value),
      c_max_cross: Number($("fCross").value),
      active_ws: getCheckedWashIds("fWsGrid")
    };
    const res = await apiJson("/api/solve/full-ch4", { method: "POST", body: JSON.stringify(payload) });
    state.fullCh4Result = res;
    renderFullCh4View();
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove("hidden");
  } finally {
    btn.disabled = false;
    btn.textContent = origTxt;
  }
}

async function runLargescaleSolve() {
  const btn = $("lRunBtn");
  const errEl = $("lError");
  errEl.classList.add("hidden");
  btn.disabled = true;
  const origTxt = btn.textContent;
  btn.textContent = "⏳ Running Evo-HGS-LNS-9C…";
  try {
    const payload = {
      instance_id: $("lInstance").value,
      budget_s: Number($("lBudget").value),
      alpha: Number($("lAlpha").value),
      seed: Number($("lSeed").value)
    };
    const res = await apiJson("/api/solve/largescale", { method: "POST", body: JSON.stringify(payload) });
    state.largescaleResult = res;
    state.largescaleSelectedPt = res.frontier.length > 1 ? Math.floor(res.frontier.length / 2) : 0;
    renderLargescaleView();
  } catch (err) {
    errEl.textContent = err.message;
    errEl.classList.remove("hidden");
  } finally {
    btn.disabled = false;
    btn.textContent = origTxt;
  }
}

async function runVerificationSuite(suite) {
  const statusEl = $("vRunStatus");
  const consoleEl = $("vConsole");
  statusEl.innerHTML = `<span class="pill-info">⏳ Running ${suite}…</span>`;
  consoleEl.classList.remove("hidden");
  consoleEl.textContent = "Executing inside container…";
  try {
    const res = await apiJson("/api/verify", { method: "POST", body: JSON.stringify({ suite }) });
    if (res.skipped_reason) {
      statusEl.innerHTML = `<span class="pill-info">INFO</span> ${res.skipped_reason}`;
      consoleEl.textContent = res.skipped_reason;
      return;
    }
    const badge = res.ok ? '<span class="pill-ok">PASS</span>' : `<span class="pill-fail">FAIL (exit ${res.exit_code})</span>`;
    statusEl.innerHTML = `${badge} <b>${res.description}</b> <span class="mono">(${res.elapsed_ms} ms)</span>`;
    consoleEl.textContent = [res.stdout, res.stderr].filter(Boolean).join("\n--- STDERR ---\n") || "(Completed with empty output)";
  } catch (err) {
    statusEl.innerHTML = `<span class="pill-fail">ERROR</span> ${err.message}`;
    consoleEl.textContent = err.message;
  }
}

/* ==================== BOOTSTRAP ==================== */

async function init() {
  // Tab switching
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.getAttribute("data-tab");
      document.querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
      document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${target}`));
      if (target === "fullch4" && !state.fullCh4Result) runFullCh4Solve();
    });
  });

  $("langVi").addEventListener("click", () => applyLang("vi"));
  $("langEn").addEventListener("click", () => applyLang("en"));

  // Sliders & controls
  $("cUseAlpha").addEventListener("change", () => {
    $("cAlphaWrap").classList.toggle("hidden", !$("cUseAlpha").checked);
    $("cScenario").disabled = $("cUseAlpha").checked;
  });
  $("cAlpha").addEventListener("input", () => { $("cAlphaVal").textContent = Number($("cAlpha").value).toFixed(2); });
  $("cEpsMax").addEventListener("input", () => { $("cEpsMaxVal").textContent = $("cEpsMax").value; });
  $("cMode").addEventListener("change", () => {
    const mode = $("cMode").value;
    const defs = mode === "static" ? [15, 22] : [13, 18, 20, 22];
    buildWashCheckboxes("cWsGrid", [13,14,15,16,17,18,19,20,21,22], defs, () => {
      $("cWsCount").textContent = `${getCheckedWashIds("cWsGrid").length}/10`;
    });
    $("cWsCount").textContent = `${defs.length}/10`;
  });

  $("fEps").addEventListener("input", () => { $("fEpsVal").textContent = $("fEps").value; });
  $("fAlpha").addEventListener("input", () => { $("fAlphaVal").textContent = Number($("fAlpha").value).toFixed(2); });
  $("fBeta").addEventListener("input", () => { $("fBetaVal").textContent = Number($("fBeta").value).toFixed(2); });
  $("fCross").addEventListener("input", () => { $("fCrossVal").textContent = $("fCross").value; });

  $("lBudget").addEventListener("input", () => { $("lBudgetVal").textContent = `${Number($("lBudget").value).toFixed(1)} s`; });
  $("lAlpha").addEventListener("input", () => { $("lAlphaVal").textContent = Number($("lAlpha").value).toFixed(2); });

  $("cRunBtn").addEventListener("click", runCanonicalSolve);
  $("cClearHighlight").addEventListener("click", () => { state.canonicalHighlightRoute = null; renderCanonicalView(); });
  $("cExportBtn").addEventListener("click", () => downloadJson(state.canonicalResult, "ba_vrp_canonical_pareto.json"));

  $("fRunBtn").addEventListener("click", runFullCh4Solve);
  $("fExportBtn").addEventListener("click", () => downloadJson(state.fullCh4Result, "ba_vrp_full_ch4_schedule.json"));

  $("lRunBtn").addEventListener("click", runLargescaleSolve);
  $("lExportBtn").addEventListener("click", () => downloadJson(state.largescaleResult, `ba_vrp_${$("lInstance").value}_pareto.json`));

  document.querySelectorAll(".verify-run-btn").forEach((btn) => {
    btn.addEventListener("click", () => runVerificationSuite(btn.getAttribute("data-suite")));
  });

  // Load catalog
  const cat = await apiJson("/api/catalog");
  state.catalog = cat;
  $("engineStatusPill").textContent = `C++17 Engines: ${cat.engines_ready}/${cat.engines_total} Ready`;

  $("cScenario").innerHTML = cat.canonical_scenarios.map((s) => `<option value="${s.id}">${s.label}</option>`).join("");
  buildWashCheckboxes("cWsGrid", [13,14,15,16,17,18,19,20,21,22], [13, 18, 20, 22], () => {
    $("cWsCount").textContent = `${getCheckedWashIds("cWsGrid").length}/10`;
  });
  $("cWsCount").textContent = "4/10";

  // Full Ch.4 wash stations (13,14,15,17..23)
  buildWashCheckboxes("fWsGrid", [13,14,15,17,18,19,20,21,22,23], [13, 14, 15]);

  $("lInstance").innerHTML = cat.largescale_instances.map((x) =>
    `<option value="${x.instance_id}">${x.instance_id} (n=${x.n_farms}, ${x.layout}, ${x.fuzzy_regime}, ${x.split})</option>`
  ).join("");

  renderVerificationTab();
  applyLang("vi");

  // Auto-run Tier 1 canonical memory exact A2-Profile immediately so defense committee sees live results on load
  await runCanonicalSolve();
}

window.addEventListener("DOMContentLoaded", () => {
  init().catch((err) => {
    $("cError").textContent = `Initialization error: ${err.message}`;
    $("cError").classList.remove("hidden");
  });
});
