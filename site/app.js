"use strict";
(() => {
const $ = i => document.getElementById(i);
const esc = s => String(s).replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const num = (v, nd = 1, sign = false) => v == null || isNaN(v) ? "–" : (sign && v > 0 ? "+" : "") + v.toLocaleString("de-DE", {minimumFractionDigits: nd, maximumFractionDigits: nd});
const M = ["Jan","Feb","Mär","Apr","Mai","Jun","Jul","Aug","Sep","Okt","Nov","Dez"];
const QN = {fuehrend: "Führend", schwaecher: "Schwächer werdend", nachzuegler: "Nachzügler", erholung: "Erholung"};
const QC = {fuehrend: "var(--skyd)", schwaecher: "var(--org)", nachzuegler: "var(--mut)", erholung: "#0f7b4a"};
const Q = [["Führend","var(--lead)",1,0],["Schwächer werdend","var(--weak)",1,1],["Nachzügler","var(--lag)",0,1],["Erholung","var(--imp)",0,0]];
const PH_TEXT = ["Finanzen, Zykl. Konsum, Immobilien","Tech, Industrie, Kommunikation","Energie, Grundstoffe","Versorger, Gesundheit, Basiskonsum"];
const fmtDate = s => new Date(s + (s.length === 10 ? "T12:00:00Z" : "")).toLocaleDateString("de-DE", {day: "2-digit", month: "2-digit", year: "numeric"});

let D = null, cur = "usa", tailLen = 6;

function rrg(svg, items) {
  const W = svg.clientWidth, H = svg.clientHeight, p = 28;
  if (!W || !H) return;
  // Skala: größte Abweichung von 100 in den sichtbaren Schweifen, mind. 2
  let ext = 2;
  items.forEach(it => it.tail.slice(0, tailLen).forEach(([a, b]) => { ext = Math.max(ext, Math.abs(a - 100), Math.abs(b - 100)); }));
  ext = Math.ceil(ext * 1.12 * 2) / 2;
  const x = v => p + (v - 100 + ext) / (2 * ext) * (W - 2 * p), y = v => H - p - (v - 100 + ext) / (2 * ext) * (H - 2 * p);
  const cx = x(100), cy = y(100);
  let s = Q.map(([l, c, rx, by]) => `<rect x="${rx ? cx : p}" y="${by ? cy : p}" width="${rx ? W - p - cx : cx - p}" height="${by ? H - p - cy : cy - p}" fill="${c}"/><text x="${rx ? W - p - 8 : p + 8}" y="${by ? H - p - 10 : p + 20}" text-anchor="${rx ? "end" : "start"}" font-size="14" font-weight="600" fill="var(--mut)">${l}</text>`).join("");
  s += `<line x1="${p}" x2="${W - p}" y1="${cy}" y2="${cy}" stroke="var(--line)"/><line y1="${p}" y2="${H - p}" x1="${cx}" x2="${cx}" stroke="var(--line)"/>`;
  s += `<text x="${W / 2}" y="${H - 6}" text-anchor="middle" font-size="13" fill="var(--mut)">RS-Ratio (relative Stärke) →</text><text transform="translate(12 ${H / 2}) rotate(-90)" text-anchor="middle" font-size="13" fill="var(--mut)">RS-Momentum →</text>`;
  const L = []; let lab = "";
  items.forEach(it => {
    const c = QC[it.quadrant], P = it.tail.slice(0, tailLen).map(([a, b]) => [x(a), y(b)]);
    s += `<polyline points="${P.slice().reverse().map(q => q.join(",")).join(" ")}" fill="none" stroke="${c}" stroke-width="2" stroke-opacity=".55"/>`;
    s += P.slice(1).map(q => `<circle cx="${q[0]}" cy="${q[1]}" r="2.5" fill="${c}" opacity=".5"/>`).join("");
    const [hx, hy] = P[0], right = hx < W - 110, tw = it.name.length * 7.6, x0 = right ? hx + 11 : hx - 11 - tw; let ly = hy + 4;
    for (let k = 0; k < 12 && L.some(b => x0 < b[0] + b[2] && x0 + tw > b[0] && Math.abs(ly - b[1]) < 15); k++) ly += (k % 2 ? -1 : 1) * 15 * (k + 1);
    L.push([x0, ly, tw]);
    s += `<circle cx="${hx}" cy="${hy}" r="7" fill="${c}" stroke="var(--bg)" stroke-width="2"><title>${esc(it.name)} (${esc(it.ticker)}): RS-Ratio ${num(it.ratio, 2)}, Momentum ${num(it.mom, 2)}, ${QN[it.quadrant]}</title></circle>`;
    lab += `<text x="${hx + (right ? 11 : -11)}" y="${ly}" text-anchor="${right ? "start" : "end"}" font-size="13" font-weight="600" fill="var(--ink)" paint-order="stroke" stroke="var(--bg)" stroke-width="3">${esc(it.name)}</text>`;
  });
  svg.innerHTML = s + lab;
}

function clock(svg, ph) {
  const W = svg.clientWidth, H = svg.clientHeight, cx = W / 2, cy = H / 2, ro = Math.min(W, H) / 2 - 6, ri = ro * .52;
  if (!W) return;
  const names = D.clock_phases.map(p => p.name);
  const arc = (a0, a1, r) => [Math.cos(a0) * r + cx, Math.sin(a0) * r + cy, Math.cos(a1) * r + cx, Math.sin(a1) * r + cy];
  const cols = ["var(--sky)", "#8fd0f0", "var(--org)", "#b9c4d0"];
  let s = names.map((n, i) => {
    const a0 = -Math.PI / 2 + i * Math.PI / 2 + .02, a1 = a0 + Math.PI / 2 - .04, [x0, y0, x1, y1] = arc(a0, a1, ro), [x2, y2, x3, y3] = arc(a1, a0, ri), am = (a0 + a1) / 2, rm = (ro + ri) / 2;
    const w = n.split(" "); if (w.length < 2) w.push("");
    return `<path d="M${x0} ${y0}A${ro} ${ro} 0 0 1 ${x1} ${y1}L${x2} ${y2}A${ri} ${ri} 0 0 0 ${x3} ${y3}Z" fill="${cols[i]}" opacity=".85"/><text x="${cx + Math.cos(am) * rm}" y="${cy + Math.sin(am) * rm - 4}" text-anchor="middle" font-size="13" font-weight="600" fill="#0a1a2c">${w[0]}</text><text x="${cx + Math.cos(am) * rm}" y="${cy + Math.sin(am) * rm + 12}" text-anchor="middle" font-size="13" font-weight="600" fill="#0a1a2c">${w[1]}</text>`;
  }).join("");
  const a = -Math.PI / 2 + ph * Math.PI / 2;
  s += `<line x1="${cx}" y1="${cy}" x2="${cx + Math.cos(a) * (ri - 6)}" y2="${cy + Math.sin(a) * (ri - 6)}" stroke="var(--ink)" stroke-width="4" stroke-linecap="round"/><circle cx="${cx}" cy="${cy}" r="7" fill="var(--ink)"/>`;
  const i = Math.floor(ph) % 4;
  $("phase").textContent = `Geschätzte Phase: ${names[i]}. Typisch vorne: ${PH_TEXT[i]}.`;
  svg.innerHTML = s;
}

function render() {
  if (!D) return;
  const d = D.regions[cur] || Object.values(D.regions)[0];
  document.querySelectorAll(".sw button").forEach(b => { b.setAttribute("aria-pressed", b.dataset.r === cur); b.hidden = !D.regions[b.dataset.r]; });
  document.querySelectorAll(".ctl button").forEach(b => b.setAttribute("aria-pressed", +b.dataset.t === tailLen));
  $("title").textContent = d.title;
  $("sub").textContent = d.summary;
  const rg = d.regime;
  $("regime").textContent = rg.score == null ? "keine Daten" : `${rg.label} · ${rg.score}/100`;
  $("needle").style.left = `calc(${rg.score ?? 50}% - 2px)`;
  $("inds").innerHTML = rg.indicators.map(i => `<div class="ind"><b><span class="dot ${i.signal}"></span>${esc(i.name)}</b><span>${esc(i.text)}</span>${i.date ? `<small>Stand ${fmtDate(i.date)} · FRED ${esc(i.series)}</small>` : ""}</div>`).join("");
  const unit = d.kind === "laender" ? "Länder" : "Sektoren";
  $("rrgnote").textContent = `${unit} relativ zum ${d.benchmark.name} (${d.benchmark.ticker}), Wochendaten bis ${fmtDate(d.as_of)}. Rechts = stärker als der Markt, oben = Stärke nimmt zu. Der Schweif zeigt die letzten ${tailLen} Wochen, der große Punkt die aktuelle Woche.`;
  rrg($("rrg"), d.items);
  $("clockbox").hidden = !d.clock;
  if (d.clock) clock($("clock"), d.clock.phase);
  const nx = d.items.filter(i => i.quadrant === "erholung").sort((a, b) => b.mom - a.mom);
  $("next").innerHTML = nx.map(i => `<li><b>${esc(i.name)}</b><small>Momentum ${num(i.mom, 1)}, RS-Ratio ${num(i.ratio, 1)}</small></li>`).join("") || "<li>Derzeit keiner</li>";
  const m = new Date().getMonth();
  $("heat").innerHTML = `<div></div>` + M.map((x, i) => `<div class="${i === m ? "cur" : ""}">${x}</div>`).join("") + d.seasonality.map(r => `<div class="n">${esc(r.name)}</div>` + M.map((_, i) => {
    const v = r.avg[i];
    if (v == null) return `<div class="${i === m ? "cur" : ""}">–</div>`;
    const a = Math.min(Math.abs(v) / 2, 1) * .85;
    return `<div class="${i === m ? "cur" : ""}" style="background:${v >= 0 ? `rgba(79,179,232,${a})` : `rgba(255,122,26,${a})`}" title="${esc(r.name)} ${M[i]}: Ø ${num(v, 2, true)} %-Pkt., in ${r.hit[i]} % der ${r.n[i]} Jahre besser als der Markt">${num(v, 1, true)}</div>`;
  }).join("")).join("");
  const yrs = Math.max(...d.seasonality.flatMap(r => r.n));
  $("heatnote").textContent = `Durchschnittliche Mehrrendite je Kalendermonat gegenüber dem ${d.benchmark.name}, bis zu ${yrs} Jahre (jüngere ETFs haben weniger). Aktueller Monat umrandet. Maus auf eine Zelle zeigt Trefferquote und Anzahl Jahre. Nur Rückenwind, kein Signal für sich.`;
  const perf = d.items.map(i => [i.name, i.perf_rel, i.perf_abs]);
  const mx = Math.max(0.1, ...perf.map(p => Math.abs(p[1] ?? 0)));
  $("perfnote").textContent = `Mehr- oder Minderrendite gegenüber dem ${d.benchmark.name} in den letzten ${D.params.perf_weeks} Wochen, in Prozentpunkten. Bestätigt oder widerspricht dem Rad.`;
  $("flows").innerHTML = perf.map(([n, v, ab]) => { const w = Math.abs(v ?? 0) / mx * 50; return `<div class="bar" title="${esc(n)}: absolut ${num(ab, 1, true)} %"><span>${esc(n)}</span><div class="trk"><i style="${v >= 0 ? `left:50%;background:var(--sky)` : `right:50%;background:var(--org)`};width:${w}%"></i></div><span>${num(v, 1, true)}</span></div>`; }).join("");
  if (D.cross) { rrg($("rrg2"), D.cross.items); $("crosstitle").textContent = D.cross.title; }
}

function go(r) { cur = D && D.regions[r] ? r : "usa"; render(); }

function fillStatic() {
  const p = D.params;
  $("stamp").textContent = D.demo ? "DEMO-DATEN · noch keine echten Kurse geladen" : `Stand ${fmtDate(D.generated)} · täglich aktualisiert`;
  $("stamp").classList.toggle("demo", D.demo);
  $("m-rrg").textContent = `Offene Näherung des Relative Rotation Graph: relative Stärke = ETF / Benchmark auf Wochenbasis, ${p.rs_smooth} Wochen geglättet. RS-Ratio = 100 + z-Wert dieser Stärke über ${p.z_window} Wochen, RS-Momentum = 100 + z-Wert ihrer wöchentlichen Veränderung. Nicht identisch mit der markengeschützten Originalformel.`;
  $("m-season").textContent = `Monatliche Rendite des ETFs minus Benchmark, gemittelt je Kalendermonat über bis zu ${p.season_years} Jahre. Der laufende Monat zählt nicht mit.`;
  $("m-regime").textContent = `FRED-Daten der Fed St. Louis. Jeder Indikator wird mit dem Wert vor ${p.regime_lookback_weeks} Wochen verglichen: grün = Richtung spricht für Risk-on, rot = dagegen, gelb = seitwärts. Score = Anteil grün (gelb zählt halb). Fed-Nettoliquidität = Fed-Bilanz minus Treasury-Konto (TGA) minus Reverse Repo.`;
  $("errs").textContent = D.errors && D.errors.length ? "Hinweise vom letzten Lauf: " + D.errors.join(" · ") : "";
}

document.querySelectorAll(".sw button").forEach(b => b.addEventListener("click", () => { location.hash = b.dataset.r; }));
document.querySelectorAll(".ctl button").forEach(b => b.addEventListener("click", () => { tailLen = +b.dataset.t; render(); }));
addEventListener("hashchange", () => go(location.hash.slice(1)));
new ResizeObserver(() => render()).observe($("rrg"));

fetch("data/latest.json?v=" + Date.now()).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); }).then(j => {
  D = j; fillStatic(); go(location.hash.slice(1));
}).catch(e => {
  $("stamp").textContent = "Daten konnten nicht geladen werden";
  $("title").textContent = "Keine Daten";
  $("sub").textContent = "data/latest.json fehlt oder ist fehlerhaft (" + e.message + "). Der Datenjob läuft über GitHub Actions.";
});
})();
