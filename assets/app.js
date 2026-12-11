const state = { scores: [], summary: null, calibration: [], band: "all", plan: "all", search: "", selected: null };

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const money = (n) => `₹${(n / 100000).toFixed(1)}L`;
const bandColor = { high: "var(--red)", watch: "var(--amber)", healthy: "var(--teal)" };

function sparkline(values, width = 110, height = 26) {
  const max = Math.max(...values, 1);
  const step = width / Math.max(values.length - 1, 1);
  const points = values.map((v, i) => `${(i * step).toFixed(1)},${(height - (v / max) * (height - 3) - 1.5).toFixed(1)}`).join(" ");
  return `<svg class="spark" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" aria-hidden="true">
    <polyline points="${points}" fill="none" stroke="#ff7a59" stroke-width="1.4" stroke-linejoin="round" opacity="0.9" /></svg>`;
}

function renderKpis() {
  const s = state.summary;
  const cards = [
    { label: "Accounts", value: s.accounts, sub: `${s.churned} churned (${s.churn_rate}%)`, cls: "" },
    { label: "AUC", value: s.auc.toFixed(2), sub: "score vs who actually churned", cls: s.auc >= 0.75 ? "good" : "warn" },
    { label: "Precision at 20", value: `${s.precision_at_20}%`, sub: `${s.lift_at_20}× the base rate`, cls: "" },
    { label: "High-risk band", value: s.high_band, sub: `score ≥ ${s.high_cut} · top 10% of the book`, cls: "warn" },
    { label: "ARR in that band", value: money(s.arr_at_risk), sub: "revenue the team should defend", cls: "" },
  ];
  $("#kpis").innerHTML = cards
    .map((c) => `<div class="kpi ${c.cls}"><div class="label">${c.label}</div><div class="value">${c.value}</div><div class="sub">${c.sub}</div></div>`)
    .join("");
}

function renderBands() {
  const counts = { all: state.scores.length, high: 0, watch: 0, healthy: 0 };
  for (const a of state.scores) counts[a.band] += 1;
  const tabs = [["all", "All"], ["high", "High risk"], ["watch", "Watch"], ["healthy", "Healthy"]];
  $("#bands").innerHTML = tabs
    .map(([key, label]) => `<button class="tab" data-band="${key}" aria-selected="${state.band === key}">${label}<span class="count">${counts[key]}</span></button>`)
    .join("");
}

function visible() {
  const q = state.search.trim().toLowerCase();
  return state.scores.filter((a) => {
    if (state.band !== "all" && a.band !== state.band) return false;
    if (state.plan !== "all" && a.plan !== state.plan) return false;
    if (q && !`${a.name} ${a.id} ${a.plan}`.toLowerCase().includes(q)) return false;
    return true;
  });
}

function renderRows() {
  const rows = visible();
  if (!rows.length) {
    $("#rows").innerHTML = "";
    $("#empty").hidden = false;
    return;
  }
  $("#empty").hidden = true;
  $("#rows").innerHTML = rows
    .map((a) => {
      const driver = a.drivers[0];
      return `<tr data-id="${esc(a.id)}" class="${state.selected === a.id ? "selected" : ""}">
        <td><span class="acct">${esc(a.name)}</span><span class="sub">${esc(a.id)} · ${esc(a.plan)} · <span class="pill ${a.band}">${a.band}</span></span></td>
        <td class="num">${money(a.arr)}</td>
        <td class="num">${a.score.toFixed(1)}<div class="bar"><span style="width:${Math.min(100, a.score)}%;background:${bandColor[a.band]}"></span></div></td>
        <td>${esc(driver.label)}<span class="sub">+${driver.contribution} pts</span></td>
        <td class="spark-col">${sparkline(a.usage_30d)}</td>
      </tr>`;
    })
    .join("");
}

function renderDetail() {
  const a = state.scores.find((x) => x.id === state.selected);
  if (!a) {
    $("#detail").innerHTML = `<h2>Pick an account</h2>
      <p class="hint">Every score is the weighted sum of five factors, each in plain language. Select an account to see which factors pushed it up, and by how much.</p>`;
    return;
  }
  const factors = Object.entries(a.factors)
    .sort((x, y) => y[1].weight * y[1].risk - x[1].weight * x[1].risk)
    .map(([key, f]) => `<div class="factor">
        <div class="top"><span>${esc(f.label)} <span class="sub">weight ${(f.weight * 100).toFixed(0)}%</span></span><span>+${(f.weight * f.risk * 100).toFixed(1)}</span></div>
        <div class="track"><span style="width:${Math.round(f.risk * 100)}%"></span></div>
        <div class="why">${esc(f.why)}</div>
      </div>`)
    .join("");
  $("#detail").innerHTML = `
    <h2>${esc(a.name)}</h2>
    <p class="hint">${esc(a.id)} · ${esc(a.plan)} · ${money(a.arr)} ARR · ${a.seats_active}/${a.seats} seats active</p>
    <div style="display:flex;align-items:baseline;gap:10px">
      <span style="font:30px/1 var(--mono);color:${bandColor[a.band]}">${a.score.toFixed(1)}</span>
      <span class="pill ${a.band}">${a.band} risk</span>
    </div>
    <h3>Where the risk comes from</h3>
    ${factors}
    <h3>Last 30 days</h3>
    ${sparkline(a.usage_30d, 330, 48)}
    <p class="hint" style="margin-top:8px">${esc(a.usage_change)}</p>`;
}

function renderCalibration() {
  $("#calibration").innerHTML = `<thead><tr><th>Slice</th><th>Score range</th><th>Accounts</th><th>Churned</th><th>Churn rate</th></tr></thead>
    <tbody>${state.calibration
      .map((row) => `<tr><td>${esc(row.band)}</td><td>${esc(row.score_range)}</td><td>${row.accounts}</td><td>${row.churned}</td><td class="rate">${row.rate}%</td></tr>`)
      .join("")}</tbody>`;
}

function render() {
  renderKpis();
  renderBands();
  renderRows();
  renderDetail();
  renderCalibration();
}

async function boot() {
  const opts = { cache: "no-cache" };
  const [scores, summary] = await Promise.all([
    fetch("data/scores.json", opts).then((r) => r.json()),
    fetch("data/summary.json", opts).then((r) => r.json()),
  ]);
  state.scores = scores;
  state.summary = summary.summary;
  state.calibration = summary.calibration;
  state.selected = scores[0]?.id ?? null;
  $("#meta").innerHTML = `${state.summary.accounts} accounts · ${state.summary.churned} churned<br />bands from the book's own distribution`;

  $("#bands").addEventListener("click", (e) => {
    const tab = e.target.closest("[data-band]");
    if (!tab) return;
    state.band = tab.dataset.band;
    render();
  });
  $("#plan").addEventListener("change", (e) => {
    state.plan = e.target.value;
    render();
  });
  $("#search").addEventListener("input", (e) => {
    state.search = e.target.value;
    render();
  });
  $("#rows").addEventListener("click", (e) => {
    const tr = e.target.closest("[data-id]");
    if (!tr) return;
    state.selected = tr.dataset.id;
    render();
  });
  render();
}

boot();
