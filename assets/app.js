/* Strayline — Bento Dashboard & Live Screening Client */

const state = {
  meta: null,
  overview: null,
  loginAttempts: 1,
  qcLogin: 1,
  qcDuration: 110,
  qcAge: 45,
  lastAssessment: null,
  lastInput: null,
  sessionHistory: [],
  batchData: null,
  batchFilter: "Semua",
  batchQuery: "",
};

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));

function esc(val) {
  return String(val ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function fmtMoney(num) {
  return "$" + Number(num || 0).toLocaleString("en-US", { maximumFractionDigits: 0 });
}

function showToast(msg) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => el.classList.remove("show"), 2600);
}

/* ---------- Navigation ---------- */
function switchView(name) {
  $$(".view").forEach((v) => v.classList.toggle("active", v.id === `view-${name}`));
  $$(".rail-btn").forEach((b) => b.classList.toggle("active", b.dataset.nav === name));
  window.scrollTo({ top: 0, behavior: "smooth" });
}

/* ---------- Bento Home: Left Feed ---------- */
function renderHomeFeed(query = "") {
  if (!state.overview) return;
  const q = query.trim().toLowerCase();
  const list = state.overview.recent_transactions.filter((r) => {
    if (!q) return true;
    return (
      r.id.toLowerCase().includes(q) ||
      r.location.toLowerCase().includes(q) ||
      r.channel.toLowerCase().includes(q) ||
      r.reason.toLowerCase().includes(q) ||
      r.status.toLowerCase().includes(q)
    );
  });

  const el = $("#home-feed");
  if (list.length === 0) {
    el.innerHTML = `<p class="bento-sub" style="padding:18px 8px;text-align:center;">Tidak ada transaksi yang cocok.</p>`;
    return;
  }

  const ringR = 17;
  const ringCirc = 2 * Math.PI * ringR;

  el.innerHTML = list
    .map((r) => {
      const isCredit = r.transaction_type === "Credit";
      const sign = isCredit ? "+" : "-";
      const dirClass = isCredit ? "in" : "out";
      const dirTitle = isCredit ? "Dana masuk (Credit)" : "Dana keluar (Debit)";
      const dirSvg = isCredit
        ? `<svg width="9" height="9" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><line x1="17" y1="7" x2="7" y2="17"/><polyline points="17 17 7 17 7 7"/></svg>`
        : `<svg width="9" height="9" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><line x1="7" y1="17" x2="17" y2="7"/><polyline points="7 7 17 7 17 17"/></svg>`;
      const dashOffset = ringCirc * (1 - Math.max(r.score, 6) / 100);
      const where = [r.channel, r.location].filter(Boolean).join(" · ");

      return `
        <div class="feed-row" data-feed-id="${esc(r.id)}">
          <div class="feed-left">
            <div class="feed-ring" title="Skor waspada ${r.score} · ${dirTitle}">
              <svg class="ring-svg" viewBox="0 0 42 42" aria-hidden="true">
                <circle class="feed-ring-track" cx="21" cy="21" r="${ringR}" fill="none" stroke-width="3.4"></circle>
                <circle class="feed-ring-prog ${esc(r.tone)}" cx="21" cy="21" r="${ringR}" fill="none" stroke-width="3.4"
                        stroke-linecap="round" stroke-dasharray="${ringCirc.toFixed(2)}" stroke-dashoffset="${dashOffset.toFixed(2)}"></circle>
              </svg>
              <span class="feed-ring-num tnum">${r.score}</span>
              <span class="feed-dir ${dirClass}">${dirSvg}</span>
            </div>
            <div class="feed-info">
              <div class="feed-id">${esc(r.id)}</div>
              <div class="feed-meta">${esc(where)}</div>
            </div>
          </div>
          <div class="feed-right">
            <div class="feed-amt tnum">${sign}${fmtMoney(r.amount)}</div>
            <div class="feed-status ${esc(r.tone)}">${esc(r.status)}</div>
          </div>
        </div>`;
    })
    .join("");

  el.querySelectorAll("[data-feed-id]").forEach((rowEl) => {
    rowEl.addEventListener("click", () => {
      const tx = state.overview.recent_transactions.find((x) => x.id === rowEl.dataset.feedId);
      if (tx) openRowDrawer(tx);
    });
  });
}

/* ---------- Bento Home: Hatched Donut Ring (Reference Signature) ---------- */
function renderHatchedDonut(ov) {
  const cx = 95, cy = 95, r = 72;
  const circ = 2 * Math.PI * r;
  const gap = 14; // visual gap between rounded segments

  const sLow = ov.shares.low / 100;
  const sMid = ov.shares.mid / 100;
  const sHigh = ov.shares.high / 100;

  const lLow = Math.max(8, circ * sLow - gap);
  const lMid = Math.max(8, circ * sMid - gap);
  const lHigh = Math.max(8, circ * sHigh - gap);

  const offLow = 0;
  const offMid = -(lLow + gap);
  const offHigh = -(lLow + gap + lMid + gap);

  const attentionPct = Math.round(ov.shares.mid + ov.shares.high);

  $("#home-donut").innerHTML = `
    <svg viewBox="0 0 190 190" role="img" aria-label="Sebaran tingkat risiko">
      <defs>
        <pattern id="sl-hatch" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(42)">
          <rect width="8" height="8" fill="#1f211e" />
          <line x1="0" y1="0" x2="0" y2="8" stroke="#f3efe4" stroke-width="3.6" />
        </pattern>
      </defs>
      <g transform="rotate(-110 95 95)">
        <circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="url(#sl-hatch)"
                stroke-width="24" stroke-linecap="round"
                stroke-dasharray="${lLow.toFixed(1)} ${circ.toFixed(1)}"
                stroke-dashoffset="${offLow.toFixed(1)}" />
        <circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#e3cf9b"
                stroke-width="24" stroke-linecap="round"
                stroke-dasharray="${lMid.toFixed(1)} ${circ.toFixed(1)}"
                stroke-dashoffset="${offMid.toFixed(1)}" />
        <circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#e57368"
                stroke-width="24" stroke-linecap="round"
                stroke-dasharray="${lHigh.toFixed(1)} ${circ.toFixed(1)}"
                stroke-dashoffset="${offHigh.toFixed(1)}" />
      </g>
    </svg>
    <div class="donut-center">
      <strong class="tnum">${attentionPct}%</strong>
      <span>perlu perhatian</span>
    </div>
  `;

  $("#home-donut-legend").innerHTML = `
    <span class="legend-item"><span class="dot low"></span>Aman <b>${ov.shares.low}%</b></span>
    <span class="legend-item"><span class="dot mid"></span>Perlu dicek <b>${ov.shares.mid}%</b></span>
    <span class="legend-item"><span class="dot high"></span>Mencurigakan <b>${ov.shares.high}%</b></span>
  `;
}

/* ---------- Bento Home: Rounded Vertical Sage Bars ---------- */
function renderVerticalBars(buckets) {
  $("#home-vbars").innerHTML = buckets
    .map((b) => {
      const h = Math.max(12, Math.round(b.flagged_pct));
      return `
        <div class="vbar-col" title="${esc(b.label)}: ${b.flagged_pct}% ditandai (${b.count} transaksi)">
          <span class="vbar-pct tnum">${Math.round(b.flagged_pct)}%</span>
          <div class="vbar-track">
            <div class="vbar-fill" style="height:${h}%"></div>
          </div>
          <span class="vbar-lbl">${esc(b.label)}</span>
        </div>`;
    })
    .join("");
}

/* ---------- Bento Home: Quick Check Converter Card ---------- */
let qcTimer = null;

function readQuickCheckPayload() {
  return {
    transaction_amount: Math.max(0, Number($("#qc-amount").value) || 0),
    account_balance: Math.max(0, Number($("#qc-balance").value) || 0),
    transaction_duration: state.qcDuration,
    login_attempts: state.qcLogin,
    customer_age: state.qcAge,
    channel: "Online",
    transaction_type: "Debit",
    location: "Houston",
  };
}

async function refreshQuickCheck() {
  const payload = readQuickCheckPayload();
  $("#qc-login-cycle").textContent = `Login: ${state.qcLogin}×`;
  $("#qc-login-hint").textContent = `${state.qcLogin}× login · ${Math.round(state.qcDuration)} dtk`;
  try {
    const resp = await fetch("/api/assess", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resp.ok) return;
    const res = await resp.json();
    const badge = $("#qc-status-badge");
    badge.className = `badge ${res.tone} tnum`;
    badge.textContent = `${res.status} · ${res.score}`;
  } catch {
    /* ignore transient input error */
  }
}

function scheduleQuickCheck() {
  clearTimeout(qcTimer);
  qcTimer = setTimeout(refreshQuickCheck, 140);
}

/* ---------- Shared Result Markup (Cek Detail & Drawer) ---------- */
function renderResultMarkup(res, { includeDecisions = true } = {}) {
  const r = 52;
  const circ = 2 * Math.PI * r;
  const offset = circ * (1 - res.score / 100);

  let factorsHtml = "";
  if (res.factors && res.factors.length > 0) {
    const totalPts = Math.max(res.factors.reduce((s, f) => s + f.points, 0), 1);
    factorsHtml = res.factors
      .map((f) => {
        const pct = Math.max(6, Math.round((100 * f.points) / totalPts));
        return `
          <div class="factor-item">
            <div class="factor-row">
              <span>${esc(f.label)}</span>
              <span class="factor-pts tnum">+${Math.round(f.points)}</span>
            </div>
            <div class="bar"><i class="${esc(res.tone)}" style="width:${pct}%"></i></div>
            <p class="factor-desc">${esc(f.text)}</p>
          </div>`;
      })
      .join("");
  } else {
    factorsHtml = `<p class="bento-sub">Tidak ada faktor yang menonjol. Semua angka berada dalam kisaran biasa.</p>`;
  }

  const decisionsHtml = includeDecisions
    ? `
      <div class="decision-row">
        <span class="decision-label">Catat keputusan:</span>
        <div class="decision-btns">
          <button type="button" class="btn btn-dark btn-sm" data-decide="Disetujui">Setujui</button>
          <button type="button" class="btn btn-dark btn-sm" data-decide="Ditandai dicek">Tandai dicek</button>
          <button type="button" class="btn btn-dark btn-sm" data-decide="Ditahan">Tahan</button>
        </div>
      </div>`
    : "";

  return `
    <div class="bento-card">
      <div class="result-top">
        <div class="gauge">
          <svg width="124" height="124" viewBox="0 0 124 124">
            <circle class="gauge-track" cx="62" cy="62" r="${r}" fill="none" stroke-width="11"></circle>
            <circle class="gauge-ring ${esc(res.tone)}" cx="62" cy="62" r="${r}" fill="none" stroke-width="11"
                    stroke-linecap="round" stroke-dasharray="${circ.toFixed(1)}" stroke-dashoffset="${offset.toFixed(1)}"></circle>
          </svg>
          <div class="gauge-center">
            <strong class="tnum">${res.score}</strong>
            <span>dari 100</span>
          </div>
        </div>
        <div class="result-heading">
          <span class="badge ${esc(res.tone)}">${esc(res.status)}</span>
          <h3>${esc(res.verdict)}</h3>
          <p>${esc(res.advice)}</p>
          ${res.context ? `<div class="result-ctx">${esc(res.context)}</div>` : ""}
        </div>
      </div>

      <div class="advice-box">
        <span>Saran kami</span>
        <strong>${esc(res.action)}</strong>
      </div>

      <div class="factors">
        <h4>Apa yang membuat skornya naik?</h4>
        ${factorsHtml}
      </div>

      ${decisionsHtml}

      <p class="result-foot">${esc(res.rarity_text)} Skor membantu memprioritaskan pemeriksaan, bukan bukti penipuan.</p>
    </div>`;
}

/* ---------- Full Form (View 2: Cek Transaksi) ---------- */
function setLoginAttempts(val) {
  state.loginAttempts = Number(val);
  $$("#login-segmented .seg-btn").forEach((btn) => {
    btn.classList.toggle("active", Number(btn.dataset.login) === state.loginAttempts);
  });
}

function fillForm(data) {
  $("#f-amount").value = data.transaction_amount;
  $("#f-balance").value = data.account_balance;
  $("#f-duration").value = data.transaction_duration;
  $("#duration-display").textContent = `${Math.round(data.transaction_duration)} dtk`;
  setLoginAttempts(data.login_attempts);
  $("#f-age").value = data.customer_age;
  $("#age-display").textContent = `${Math.round(data.customer_age)} thn`;
  if (data.channel) $("#f-channel").value = data.channel;
  if (data.transaction_type) $("#f-type").value = data.transaction_type;
  if (data.location) $("#f-location").value = data.location;
}

function readForm() {
  return {
    transaction_amount: Number($("#f-amount").value),
    account_balance: Number($("#f-balance").value),
    transaction_duration: Number($("#f-duration").value),
    login_attempts: state.loginAttempts,
    customer_age: Number($("#f-age").value),
    channel: $("#f-channel").value,
    transaction_type: $("#f-type").value,
    location: $("#f-location").value,
  };
}

async function runSingleAssess(payload) {
  const btn = $("#btn-assess");
  btn.disabled = true;
  btn.textContent = "Memeriksa...";
  try {
    const resp = await fetch("/api/assess", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!resp.ok) throw new Error("Gagal menilai transaksi.");
    const res = await resp.json();
    state.lastAssessment = res;
    state.lastInput = payload;

    const panel = $("#result-panel");
    panel.innerHTML = renderResultMarkup(res, { includeDecisions: true });
    panel.querySelectorAll("[data-decide]").forEach((b) => {
      b.addEventListener("click", () => recordDecision(b.dataset.decide));
    });
  } catch (err) {
    showToast(err.message || "Terjadi kesalahan.");
  } finally {
    btn.disabled = false;
    btn.textContent = "Cek Transaksi Sekarang";
  }
}

function recordDecision(decision) {
  if (!state.lastAssessment || !state.lastInput) return;
  state.sessionHistory.unshift({
    amount: state.lastInput.transaction_amount,
    score: state.lastAssessment.score,
    status: state.lastAssessment.status,
    tone: state.lastAssessment.tone,
    decision,
    time: new Date().toLocaleTimeString("id-ID", { hour: "2-digit", minute: "2-digit" }),
  });
  state.sessionHistory = state.sessionHistory.slice(0, 6);
  renderHistory();
  showToast(`Keputusan dicatat: ${decision}`);
}

function renderHistory() {
  const card = $("#session-history-card");
  const list = $("#session-history-list");
  if (state.sessionHistory.length === 0) {
    card.classList.add("hidden");
    return;
  }
  card.classList.remove("hidden");
  list.innerHTML = state.sessionHistory
    .map(
      (item) => `
      <div class="history-item">
        <div class="history-left">
          <span class="badge ${esc(item.tone)}">${esc(item.status)}</span>
          <strong class="tnum">${fmtMoney(item.amount)}</strong>
          <span class="field-hint tnum">Skor ${item.score} · ${esc(item.time)}</span>
        </div>
        <span class="history-decision">${esc(item.decision)}</span>
      </div>`
    )
    .join("");
}

function selectFormPreset(key) {
  const preset = state.meta?.presets.find((p) => p.key === key);
  if (!preset) return;
  $$("#preset-strip .btn").forEach((b) => b.classList.toggle("active", b.dataset.preset === key));
  fillForm(preset.data);
  runSingleAssess(preset.data);
}

/* ---------- Batch CSV Monitor (View 3) ---------- */
function renderBatch() {
  const data = state.batchData;
  if (!data) return;

  $("#batch-empty").classList.add("hidden");
  $("#batch-results").classList.remove("hidden");

  const n = Math.max(data.total, 1);
  $("#batch-kpis").innerHTML = `
    <div class="kpi"><div class="kpi-label">Total diperiksa</div><div class="kpi-val tnum">${data.total.toLocaleString("id-ID")}</div><div class="kpi-sub">transaksi dalam file</div></div>
    <div class="kpi"><div class="kpi-label">Mencurigakan</div><div class="kpi-val high tnum">${data.counts.high.toLocaleString("id-ID")}</div><div class="kpi-sub">${((100 * data.counts.high) / n).toFixed(1)}% · prioritas utama</div></div>
    <div class="kpi"><div class="kpi-label">Perlu dicek</div><div class="kpi-val mid tnum">${data.counts.mid.toLocaleString("id-ID")}</div><div class="kpi-sub">${((100 * data.counts.mid) / n).toFixed(1)}% · cek singkat</div></div>
    <div class="kpi"><div class="kpi-label">Rata-rata skor</div><div class="kpi-val low tnum">${Math.round(data.avg_score)}</div><div class="kpi-sub">dari skala 100</div></div>
  `;

  $("#btn-export-csv").href = `/api/batch/export/${encodeURIComponent(data.export_id)}`;
  renderBatchTable();
}

function renderBatchTable() {
  const data = state.batchData;
  if (!data) return;

  const q = state.batchQuery.trim().toLowerCase();
  const rows = data.rows.filter((r) => {
    if (state.batchFilter !== "Semua" && r.status !== state.batchFilter) return false;
    if (!q) return true;
    return (
      r.id.toLowerCase().includes(q) ||
      r.location.toLowerCase().includes(q) ||
      r.channel.toLowerCase().includes(q) ||
      r.reason.toLowerCase().includes(q)
    );
  });

  const tbody = $("#batch-tbody");
  if (rows.length === 0) {
    tbody.innerHTML = `<tr><td colspan="6" style="text-align:center;padding:28px;color:var(--ink-3);">Tidak ada transaksi yang cocok.</td></tr>`;
  } else {
    tbody.innerHTML = rows
      .slice(0, 100)
      .map((r) => {
        const where = [r.channel, r.location].filter(Boolean).join(" · ") || "—";
        return `
          <tr data-row-id="${esc(r.id)}">
            <td><strong>${esc(r.id)}</strong></td>
            <td class="tnum">${fmtMoney(r.amount)}</td>
            <td>${esc(where)}</td>
            <td>
              <div class="score-cell tnum">
                <b>${r.score}</b>
                <div class="bar"><i class="${esc(r.tone)}" style="width:${r.score}%"></i></div>
              </div>
            </td>
            <td><span class="badge ${esc(r.tone)}">${esc(r.status)}</span></td>
            <td>${esc(r.reason)}</td>
          </tr>`;
      })
      .join("");

    tbody.querySelectorAll("tr[data-row-id]").forEach((tr) => {
      tr.addEventListener("click", () => {
        const row = data.rows.find((x) => x.id === tr.dataset.rowId);
        if (row) openRowDrawer(row);
      });
    });
  }

  $("#batch-foot-count").textContent = `Menampilkan ${Math.min(rows.length, 100)} dari ${rows.length} transaksi sesuai filter.`;
}

async function loadSampleBatch() {
  const btn = $("#btn-sample-batch");
  btn.disabled = true;
  btn.textContent = "Memeriksa 150 transaksi...";
  try {
    const resp = await fetch("/api/batch/sample");
    if (!resp.ok) throw new Error("Gagal memuat data contoh.");
    state.batchData = await resp.json();
    state.batchFilter = "Semua";
    state.batchQuery = "";
    $("#batch-search").value = "";
    $$("#batch-filters .filter-btn").forEach((b) => b.classList.toggle("active", b.dataset.filter === "Semua"));
    $("#dropzone-label").textContent = "Menampilkan 150 transaksi contoh";
    renderBatch();
    showToast("150 transaksi contoh selesai diperiksa.");
  } catch (err) {
    showToast(err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Coba 150 Data Contoh";
  }
}

async function uploadBatchFile(file) {
  if (!file) return;
  if (!file.name.toLowerCase().endsWith(".csv")) {
    showToast("Format file wajib .csv");
    return;
  }
  $("#dropzone-label").textContent = `Memeriksa ${file.name}...`;
  const fd = new FormData();
  fd.append("file", file);
  try {
    const resp = await fetch("/api/batch", { method: "POST", body: fd });
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.detail || "File CSV tidak bisa diproses.");
    state.batchData = data;
    state.batchFilter = "Semua";
    state.batchQuery = "";
    $("#batch-search").value = "";
    $$("#batch-filters .filter-btn").forEach((b) => b.classList.toggle("active", b.dataset.filter === "Semua"));
    $("#dropzone-label").textContent = `${file.name} (${data.total.toLocaleString("id-ID")} transaksi)`;
    renderBatch();
    showToast(`${data.total.toLocaleString("id-ID")} transaksi selesai diperiksa.`);
  } catch (err) {
    $("#dropzone-label").textContent = "Tarik & lepas file .csv di sini, atau klik untuk memilih";
    showToast(err.message);
  }
}

/* ---------- Slide-Over Dark Drawer ---------- */
async function openRowDrawer(row) {
  $("#drawer-title").textContent = `Detail ${row.id}`;
  $("#drawer-body").innerHTML = `<p class="bento-sub">Memuat rincian penilaian...</p>`;
  $("#drawer-backdrop").classList.add("open");
  $("#detail-drawer").classList.add("open");
  $("#detail-drawer").setAttribute("aria-hidden", "false");

  try {
    const resp = await fetch("/api/assess", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        transaction_amount: row.amount,
        account_balance: row.balance,
        transaction_duration: row.duration,
        login_attempts: row.login_attempts,
        customer_age: row.age,
        channel: row.channel,
        transaction_type: row.transaction_type,
        location: row.location,
      }),
    });
    const res = await resp.json();
    const tiles = `
      <div class="drawer-meta-grid">
        <div class="meta-tile"><span>Nilai transaksi</span><strong class="tnum">${fmtMoney(row.amount)}</strong></div>
        <div class="meta-tile"><span>Saldo rekening</span><strong class="tnum">${fmtMoney(row.balance)}</strong></div>
        <div class="meta-tile"><span>Lama transaksi</span><strong class="tnum">${row.duration} detik</strong></div>
        <div class="meta-tile"><span>Percobaan login</span><strong class="tnum">${row.login_attempts} kali</strong></div>
      </div>`;
    $("#drawer-body").innerHTML = tiles + renderResultMarkup(res, { includeDecisions: false });
  } catch {
    $("#drawer-body").innerHTML = `<p class="bento-sub">Gagal memuat detail transaksi.</p>`;
  }
}

function closeDrawer() {
  $("#drawer-backdrop").classList.remove("open");
  $("#detail-drawer").classList.remove("open");
  $("#detail-drawer").setAttribute("aria-hidden", "true");
}

/* ---------- Analitik View (View 4) ---------- */
function renderBarCard(cardData, subtitle) {
  const maxPct = Math.max(...cardData.items.map((i) => i.pct), 1);
  const rows = cardData.items
    .map(
      (i) => `
      <div class="hbar-row">
        <span>${esc(i.label)}</span>
        <div class="bar"><i class="sage" style="width:${Math.max(5, (100 * i.pct) / maxPct).toFixed(0)}%"></i></div>
        <b class="tnum">${i.pct.toFixed(0)}%</b>
      </div>`
    )
    .join("");
  return `
    <div class="bento-card">
      <h3 class="bento-title">${esc(cardData.title)}</h3>
      <p class="bento-sub" style="margin-bottom:12px;">${esc(subtitle)}</p>
      ${rows}
      ${cardData.insight ? `<div class="insight-note">${esc(cardData.insight)}</div>` : ""}
    </div>`;
}

async function loadOverview() {
  const resp = await fetch("/api/overview");
  const ov = await resp.json();
  state.overview = ov;

  // Hydrate Bento Home cards
  $("#hero-volume").textContent = fmtMoney(ov.total_volume);
  $("#hero-safety").textContent = `${Math.round(ov.shares.low)}% transaksi aman dari ${ov.total.toLocaleString("id-ID")} data acuan`;
  $("#hero-flagged-line").textContent = `${ov.counts.high} Mencurigakan · ${ov.counts.mid} Perlu dicek`;

  const flaggedTotal = ov.counts.high + ov.counts.mid;
  const flaggedShare = (ov.shares.high + ov.shares.mid).toFixed(1);
  $("#wide-flagged-count").textContent = `${flaggedTotal.toLocaleString("id-ID")} Ditandai`;
  $("#wide-flagged-pill").textContent = `${flaggedShare}% perlu perhatian`;

  renderHomeFeed();
  renderHatchedDonut(ov);
  renderVerticalBars(ov.amount_buckets);

  // Hydrate Analitik view
  $("#ov-kpis").innerHTML = `
    <div class="kpi"><div class="kpi-label">Data acuan</div><div class="kpi-val tnum">${ov.total.toLocaleString("id-ID")}</div><div class="kpi-sub">transaksi contoh</div></div>
    <div class="kpi"><div class="kpi-label">Mencurigakan</div><div class="kpi-val high tnum">${ov.counts.high.toLocaleString("id-ID")}</div><div class="kpi-sub">${ov.shares.high}% dari total</div></div>
    <div class="kpi"><div class="kpi-label">Perlu dicek</div><div class="kpi-val mid tnum">${ov.counts.mid.toLocaleString("id-ID")}</div><div class="kpi-sub">${ov.shares.mid}% dari total</div></div>
    <div class="kpi"><div class="kpi-label">Rata-rata skor</div><div class="kpi-val low tnum">${Math.round(ov.avg_score)}</div><div class="kpi-sub">dari skala 100</div></div>
  `;

  const charts = [
    renderBarCard(ov.reasons, "Faktor yang paling sering mendorong skor naik."),
    ...ov.groups.map((g) => renderBarCard(g, "Persentase transaksi berstatus Perlu dicek atau Mencurigakan.")),
  ];
  $("#ov-charts").innerHTML = charts.join("");
}

/* ---------- Bootstrap ---------- */
async function init() {
  // Navigation
  $$("[data-nav]").forEach((el) => {
    el.addEventListener("click", () => switchView(el.dataset.nav));
  });

  // Global search filters home feed live (and syncs with batch search if loaded)
  $("#global-search").addEventListener("input", (e) => {
    renderHomeFeed(e.target.value);
    if (state.batchData) {
      state.batchQuery = e.target.value;
      $("#batch-search").value = e.target.value;
      renderBatchTable();
    }
  });

  // Quick Check widget bindings (Home Bento)
  $("#qc-amount").addEventListener("input", scheduleQuickCheck);
  $("#qc-balance").addEventListener("input", scheduleQuickCheck);
  $("#qc-login-cycle").addEventListener("click", () => {
    state.qcLogin = (state.qcLogin % 5) + 1;
    refreshQuickCheck();
  });
  $("#qc-run-icon").addEventListener("click", refreshQuickCheck);
  $("#qc-open-full").addEventListener("click", () => {
    const p = readQuickCheckPayload();
    fillForm(p);
    switchView("cek");
    runSingleAssess(p);
  });

  // Full form bindings (View 2)
  $("#f-duration").addEventListener("input", (e) => {
    $("#duration-display").textContent = `${e.target.value} dtk`;
  });
  $("#f-age").addEventListener("input", (e) => {
    $("#age-display").textContent = `${e.target.value} thn`;
  });
  $$("#login-segmented .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => setLoginAttempts(btn.dataset.login));
  });
  $("#assess-form").addEventListener("submit", (e) => {
    e.preventDefault();
    runSingleAssess(readForm());
  });

  // Batch bindings (View 3)
  const dropzone = $("#dropzone");
  const fileInput = $("#csv-file-input");
  dropzone.addEventListener("click", () => fileInput.click());
  dropzone.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      fileInput.click();
    }
  });
  dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    dropzone.classList.add("dragover");
  });
  dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
  dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    dropzone.classList.remove("dragover");
    if (e.dataTransfer.files.length) uploadBatchFile(e.dataTransfer.files[0]);
  });
  fileInput.addEventListener("change", () => {
    if (fileInput.files.length) uploadBatchFile(fileInput.files[0]);
  });
  $("#btn-sample-batch").addEventListener("click", loadSampleBatch);
  $$("#batch-filters .filter-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      state.batchFilter = btn.dataset.filter;
      $$("#batch-filters .filter-btn").forEach((b) => b.classList.toggle("active", b === btn));
      renderBatchTable();
    });
  });
  $("#batch-search").addEventListener("input", (e) => {
    state.batchQuery = e.target.value;
    renderBatchTable();
  });

  // Drawer bindings
  $("#drawer-close").addEventListener("click", closeDrawer);
  $("#drawer-backdrop").addEventListener("click", closeDrawer);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeDrawer();
  });

  // About flashcards
  const cards = $$("#about-flashcards .flashcard");
  const flipAllBtn = $("#btn-flip-all");
  const syncFlipBtn = () => {
    if (!flipAllBtn || cards.length === 0) return;
    const allFlipped = cards.every((c) => c.classList.contains("flipped"));
    const label = allFlipped ? "Tutup semua kartu" : "Balik semua kartu";
    flipAllBtn.classList.toggle("is-flipped", allFlipped);
    flipAllBtn.setAttribute("title", label);
    flipAllBtn.setAttribute("aria-label", label);
    flipAllBtn.setAttribute("aria-pressed", String(allFlipped));
  };
  cards.forEach((card) => {
    const toggleCard = () => {
      const flipped = card.classList.toggle("flipped");
      card.setAttribute("aria-pressed", String(flipped));
      syncFlipBtn();
    };
    card.addEventListener("click", toggleCard);
    card.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        toggleCard();
      }
    });
  });
  if (flipAllBtn) {
    flipAllBtn.addEventListener("click", () => {
      const targetState = !cards.every((c) => c.classList.contains("flipped"));
      cards.forEach((card) => {
        card.classList.toggle("flipped", targetState);
        card.setAttribute("aria-pressed", String(targetState));
      });
      syncFlipBtn();
    });
  }

  // Fetch metadata & hydrate selects + presets
  const resp = await fetch("/api/meta");
  const meta = await resp.json();
  state.meta = meta;

  const populateSelect = (sel, items, def) => {
    const el = $(sel);
    el.innerHTML = items.map((v) => `<option value="${esc(v)}">${esc(v)}</option>`).join("");
    if (def && items.includes(def)) el.value = def;
  };
  populateSelect("#f-channel", meta.channels, "ATM");
  populateSelect("#f-type", meta.transaction_types, "Debit");
  populateSelect("#f-location", meta.locations, "Detroit");

  // Quick Check mini presets on Home Bento
  const shortMap = { wajar: "Wajar", besar: "Besar", login: "Login 5×", ekstrem: "Ekstrem" };
  $("#qc-presets").innerHTML = meta.presets
    .map(
      (p) =>
        `<button type="button" class="qc-chip ${p.key === "wajar" ? "active" : ""}" data-qc-preset="${esc(p.key)}">${esc(shortMap[p.key] || p.short_label)}</button>`
    )
    .join("");
  $$("[data-qc-preset]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const p = meta.presets.find((x) => x.key === btn.dataset.qcPreset);
      if (!p) return;
      $$("[data-qc-preset]").forEach((b) => b.classList.toggle("active", b === btn));
      $("#qc-amount").value = p.data.transaction_amount;
      $("#qc-balance").value = p.data.account_balance;
      state.qcLogin = p.data.login_attempts;
      state.qcDuration = p.data.transaction_duration;
      state.qcAge = p.data.customer_age;
      refreshQuickCheck();
    });
  });

  // Full form preset strip (View 2)
  $("#preset-strip").innerHTML = meta.presets
    .map(
      (p) => `<button type="button" class="btn btn-dark btn-sm" data-preset="${esc(p.key)}">${esc(p.short_label || p.title)}</button>`
    )
    .join("");
  $$("#preset-strip [data-preset]").forEach((btn) => {
    btn.addEventListener("click", () => selectFormPreset(btn.dataset.preset));
  });

  // About counts
  const refStr = meta.reference_count.toLocaleString("id-ID");
  const aboutRef = $("#about-ref-count");
  if (aboutRef) aboutRef.textContent = refStr;
  $$(".js-ref-count").forEach((el) => {
    el.textContent = refStr;
  });

  refreshQuickCheck();
  await loadOverview();
}

init();
