const LOGO = window.LOGOS || {};
const STATE_LABEL = {starting:"starting…", stopping:"stopping…", shutdown:"stopped"};

const I = {
  auto:'<path d="M4 12a8 8 0 0 1 13.7-5.6L20 9M20 4v5h-5M20 12a8 8 0 0 1-13.7 5.6L4 15M4 20v-5h5"/>',
  hand:'<path d="M4 17l5-5-5-5M12 19h8"/>', client:'<path d="M9 3v5M15 3v5M6 8h12v3a6 6 0 0 1-12 0zM12 17v4"/>',
  service:'<circle cx="12" cy="12" r="3"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M18.7 5.3l-2.1 2.1M7.4 16.6l-2.1 2.1"/>',
  pin:'<path d="M9 3h6l-1 6 4 4H6l4-4zM12 13v8"/>', page:'<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M3 9h18"/>',
  chat:'<path d="M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-5 4v-4H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z"/>',
  small:'<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8zM19 16v4M17 18h4"/>',
  video:'<rect x="3" y="5" width="18" height="14" rx="3"/><path d="M10 9l5 3-5 3z"/>',
  image:'<rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="8.5" cy="9.5" r="1.7"/><path d="M4 18l5.5-5 3.5 3 3-2.5 4.5 4"/>',
  face:'<path d="M4 8V6a2 2 0 0 1 2-2h2M16 4h2a2 2 0 0 1 2 2v2M20 16v2a2 2 0 0 1-2 2h-2M8 20H6a2 2 0 0 1-2-2v-2M9 10v1M15 10v1M9 15c1.8 1.4 4.2 1.4 6 0"/>',
  voice:'<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
  sound:'<path d="M9 18V6l10-2v12"/><circle cx="6.500" cy="18" r="2.500"/><circle cx="16.500" cy="16" r="2.500"/>',
  imgtool:'<circle cx="6" cy="6" r="2.500"/><circle cx="6" cy="18" r="2.500"/><path d="M8 7.500L20 17M8 16.500L20 7"/>',
  ink:'<path d="M12 3c4 5 6 7.6 6 11a6 6 0 0 1-12 0c0-3.4 2-6 6-11zM9.5 15a2.6 2.6 0 0 0 2.5 2.4"/>',
  decision:'<path d="M12 21v-7M12 14L6 8M12 14l6-6M6 13V8h5M18 13V8h-5"/>',
  embed:'<circle cx="6" cy="7" r="2.2"/><circle cx="18" cy="6" r="2.2"/><circle cx="12" cy="13" r="2.2"/><circle cx="6" cy="19" r="2.2"/><circle cx="18" cy="18" r="2.2"/><path d="M7.700 8.500l2.800 3M16.500 7.600l-3 3.800M10.500 14.700l-3 2.800M13.800 14.300l2.600 2.300"/>',
  rank:'<path d="M4 6h16M4 12h11M4 18h6"/>', chart:'<path d="M4 20h16M7 16v-5M12 16V6M17 16v-8"/>', list:'<path d="M9 6h11M9 12h11M9 18h11M4.500 6h.1M4.500 12h.1M4.500 18h.1"/>', up:'<path d="M12 19V6M6 11l6-6 6 6"/>',
  box:'<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9zM4 7.5l8 4.5 8-4.5M12 12v9"/>',
  gpu:'<rect x="3" y="6" width="18" height="12" rx="2.5"/><circle cx="9" cy="12" r="2.6"/><circle cx="16" cy="12" r="2.6"/>',
  ram:'<rect x="3" y="7" width="18" height="10" rx="2"/><path d="M7 17v3M12 17v3M17 17v3M8 10v4M12 10v4M16 10v4"/>',
  cpu:'<rect x="6" y="6" width="12" height="12" rx="2"/><path d="M9 2v3M15 2v3M9 19v3M15 19v3M2 9h3M2 15h3M19 9h3M19 15h3"/>',
  temp:'<path d="M10 13.5V5a2 2 0 0 1 4 0v8.5a4 4 0 1 1-4 0z"/>', bolt:'<path d="M13 3L5 14h6l-1 7 8-11h-6z"/>', cable:'<path d="M4 12h5M15 12h5M9 8v8h2a4 4 0 0 0 0-8zM15 10h-1.5M15 14h-1.5"/>',
  clock:'<circle cx="12" cy="12" r="8.5"/><path d="M12 7v5l3.5 2"/>', lock:'<rect x="5" y="11" width="14" height="9" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  open:'<rect x="5" y="11" width="14" height="9" rx="2.5"/><path d="M8 11V8a4 4 0 0 1 7.6-1.7"/>', moon:'<path d="M19 14.5A7.5 7.5 0 0 1 9.5 5 7.5 7.5 0 1 0 19 14.5z"/>',
  wait:'<path d="M7 3h10M7 21h10M8 3c0 5 8 5 8 9s-8 4-8 9M16 3c0 5-8 5-8 9s8 4 8 9"/>', warn:'<path d="M12 4l9 16H3zM12 10v4M12 17v.2"/>', help:'<path d="M9 9a3 3 0 1 1 4.2 2.8c-.8.4-1.2 1-1.2 1.9M12 17v.2"/>',
  load:'<path d="M12 3v12M7 11l5 5 5-5M5 21h14"/>', unload:'<path d="M12 16V4M7 8l5-5 5 5M5 21h14"/>', pulse:'<path d="M3 12h4l2.5-6 4 13 2.5-7h5"/>',
  book:'<path d="M4 5c3-1 5.500-.5 8 1.500C14.500 4.500 17 4 20 5v13c-3-1-5.500-.5-8 1.500C9.500 17.500 7 17 4 18zM12 6.500v13"/>', pen:'<path d="M4 20l1-4L16 5l3 3L8 19zM14 7l3 3"/>', check:'<circle cx="12" cy="12" r="8.500"/><path d="M8.500 12.500l2.500 2.500 4.500-5"/>'
};
const svg = (p, c="") => `<svg class="${c}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${p}</svg>`;
const logo = (k, c="") => { const l = LOGO[k]; if(!l) return svg(I.box, c); return `<svg class="${c}" viewBox="0 0 24 24" fill="${l.c || "currentColor"}"${l.eo ? ' fill-rule="evenodd"' : ""} ${k === "gemma" ? ' stroke="currentColor" stroke-width=".7" style="color:' + l.c + '"' : ""} aria-hidden="true"><path d="${l.d}"/></svg>`; };
function modelIcon(name, kind){
  const n = name || "", f = [[/minimax|\bh3\b|-h3|eros|hyperflow/i,"minimax"],[/mistral|nemochonk/i,"mistral"],[/qwen/i,"qwen"],[/gemma/i,"gemma"],[/parakeet|nemotron/i,"nvidia"],[/comfyui/i,"comfyui"]].find(([r]) => r.test(n));
  if(f) return logo(f[1]);
  return svg(/inkling/i.test(n) ? I.ink : /decider|clef/i.test(n) ? I.decision : /face/i.test(n) ? I.face : /reserv/i.test(n) ? I.lock : I[kind] || I.box);
}
function ownerIcon(o){
  const l = (o.label || "").toLowerCase();
  if(o.kind === "agy") return logo("agy");
  if(o.kind === "claude") return logo("claude");
  for(const [r, k] of [[/opencode/,"opencode"],[/^pi\b/,"pi"],[/comfy/,"comfyui"]]) if(r.test(l)) return logo(k);
  return svg(/pinned from/.test(l) || /page/.test(l) ? I.page : /pinned|loaded by hand/.test(l) ? I.pin : I[o.kind] || I.hand);
}
const ownerShort = o => o.kind === "agy" ? (o.label.split(" · ")[1] || "Antigravity") : o.kind === "claude" ? (o.label.split(" · ")[1] || "Claude") : o.kind === "auto" ? "Auto" : /^asked by/i.test(o.label) ? "Client" : o.label.replace(/ in a terminal$/, "").replace(/^(Pinned|Loaded).*/, "You");
const ND_STATE = {working:["Working","pulse"], ready:["Idle","moon"], starting:["Loading","load"], stopping:["Unloading","unload"], shutdown:["Stopped","unload"], reserved:["Reserved","lock"], waiting:["Waiting","wait"], unknown:["Unknown","help"], next:["Next","clock"]};
const CFG = window.CONFIG || {};
const TZ = CFG.timezone ? {timeZone: CFG.timezone} : {};
const IGPU = String(CFG.igpu_label || "iGPU").replace(/[<>&"]/g, "");
const SLOTS = () => ((llamaItem().llama_info || {}).egpu || {}).slots || {};
function hhmm(t){
  const d = new Date(t * 1000), day = x => x.toLocaleDateString("en-GB", {...TZ, day:"numeric", month:"short"});
  const h = d.toLocaleTimeString("en-GB", {...TZ, hour:"2-digit", minute:"2-digit", hour12:false});
  return day(d) === day(new Date()) ? h : `${day(d)}, ${h}`;
}
const hwTone = p => (p == null ? "" : p >= 90 ? "bad" : p >= 70 ? "warn" : "");
const safeNum = v => { const n = Number(v); return Number.isFinite(n) ? n : null; };
const safeText = (v, suffix="") => { const n = safeNum(v); return n == null ? "unavailable" : `${n}${suffix}`; };
const gpuMemory = v => { const n = safeNum(v); return n == null ? "unavailable" : mo(n * 1048576); };
const temp = v => { const n = safeNum(v); return n == null ? "unavailable" : `${Math.round(n)} °C`; };
function gpuName(){ const g = data && data.gpu; return g && !g.error && g.name ? g.name.replace(/^NVIDIA (GeForce )?/, "") : "Graphics card"; }

const cells = (n, f) => Array.from({length:n}, (_, i) => f(i)).join("");
const fan = (x, y) => `<g transform="translate(${x} ${y})"><circle class="a-hole" r="25"/><g class="a-fan">${cells(7, i => `<path transform="rotate(${i * 360 / 7})" d="M0-5C8-9 9-17 3-22C-3-21-5-12 0-5z"/>`)}</g><circle class="a-hub" r="5"/></g>`;
const ART = {
  rtx: `<svg class="art-svg" viewBox="0 0 220 112" aria-hidden="true"><path class="a-metal" d="M4 10h10v92H4z"/><rect class="a-body" x="12" y="6" width="204" height="84" rx="12"/><path class="a-gold" d="M52 92h74v8H52z"/>${fan(62, 42)}${fan(166, 42)}<path class="a-line" d="M96 22h36M96 32h36M96 42h36M96 52h36M96 62h36"/>${cells(20, i => `<rect class="cell" x="${22 + i * 9.3}" y="76" width="7.300" height="8" rx="2"/>`)}</svg>`,
  shared: `<svg class="art-svg" viewBox="0 0 220 84" aria-hidden="true"><path class="a-body" d="M10 6h200a6 6 0 0 1 6 6v14a5 5 0 0 0 0 10v32H4V36a5 5 0 0 0 0-10V12a6 6 0 0 1 6-6z"/><path class="a-gold" d="M12 70h88v8H12zM108 70h100v8H108z"/>${cells(32, i => `<rect class="cell" x="${16 + (i >> 1) * 11.900}" y="${14 + (i % 2) * 26}" width="9.300" height="21" rx="2.500"/>`)}</svg>`,
  cpu: `<svg class="art-svg sq" viewBox="0 0 112 112" aria-hidden="true">${cells(7, i => `<path class="a-gold" d="M${24 + i * 10} 2h4v108h-4zM2 ${24 + i * 10}h108v4H2z"/>`)}<rect class="a-body" x="12" y="12" width="88" height="88" rx="12"/>${cells(16, i => `<rect class="cell" x="${23 + (i % 4) * 17.500}" y="${23 + (i >> 2) * 17.500}" width="13.500" height="13.500" rx="3.500"/>`)}</svg>`
};
const PCT = {rtx:"memory", shared:"used", cpu:"busy"};
function hwBox(kind, title, tip){
  return `<section class="hw-box" id="box-${kind}" aria-label="${esc(title)}"><div class="flow" id="nd-${kind}"></div>
    <button class="art" type="button" onclick="showHardware('${kind}')" title="${esc(tip)}" aria-label="Details: ${esc(title)}">${ART[kind]}
    <span class="art-t"><b class="hw-title">${esc(title)}</b><span class="hw-pct" id="hw-${kind}-pct">–</span><span class="hw-unit">${PCT[kind]}</span></span><span class="hw-sub" id="hw-${kind}-sub"></span></button></section>`;
}
const stat = (ic, v, t, dit) => `<span class="st" title="${esc(t)}">${svg(I[ic])}${dit ? "" : `<span class="vh">${esc(t)} </span>`}${esc(v)}</span>`;

let NODES = {};
function bubble(o, cls=""){ return `<span class="bub ${esc(o.kind)} ${cls}" title="${esc(o.label)}">${ownerIcon(o)}</span>`; }
function tile(name, kind, st, extra){ return `<span class="tile ${st}">${modelIcon(name, kind)}<i class="tile-ring"></i>${extra || ""}</span>`; }
const levelOf = key => ((data && data.live && data.live.levels) || {})[key];
const levelText = l => `Level ${l.level} of 5 in ${l.group}`;
const gauge = (l, cls="") => l && l.level ? `<i class="gauge ${cls}" style="--p:${l.level * 20}%" role="img" aria-label="${esc(levelText(l))}" title="${esc(levelText(l))}"></i>` : "";
const rated = l => l && l.level ? `<span class="lvl" title="${esc(levelText(l))}">${gauge(l)}level ${l.level}/5</span>` : "";
const keyOf = n => n.model ? "llama:" + n.model : (n.models || []).length ? (((data.live.library || []).flatMap(g => g.models).find(m => m.info.Model === n.models[0])) || {}).key : n.tool ? "tool:" + n.tool : n.id;
function flowRow(key, {name, kind, state, owner, clients=[], stats="", label, level}){
  const [word, ic] = ND_STATE[state] || [state, "help"], more = clients.length - 3;
  const riders = clients.slice(0, 3).map(c => bubble(c, "rider")).join("") + (more > 0 ? `<span class="bub rider">+${more}</span>` : "");
  const aria = `${owner.label} → ${name}, ${level && level.level ? levelText(level) + ", " : ""}${word}${label ? " " + label : ""}${clients.length ? ", answering " + clients.map(c => c.label).join(", ") : ""}`;
  return `<button type="button" class="fl ${esc(state)} w-${esc(owner.kind)}" data-k="${esc(key)}" onclick="showNode(this.dataset.k)" aria-label="${esc(aria)}">
    <span class="src">${bubble(owner)}<span class="cap">${esc(ownerShort(owner))}</span></span><span class="wire">${riders ? `<span class="riders">${riders}</span>` : ""}</span>
    ${tile(name, kind, state)}<span class="lab"><b>${esc(name)}</b>${rated(level)}<span class="state-l">${svg(I[ic])}${esc(label || word)}</span>${stats}</span><span class="wire out"></span></button>`;
}
const kindOf = n => n.kind ? n.kind : n.name === "Live face swap" ? "face" : n.where === "cpu" ? "voice" : n.where === "igpu" ? "small" : /images/.test(n.engine) ? "image" : "chat";
function ndRow(n){
  NODES[n.id] = n;
  const shown = (n.models || []).length ? n.models[0] : n.name;
  const stats = n.vram_mib || n.ram_gb >= .5 ? `<span class="sts">${n.vram_mib ? stat("gpu", (n.where === "igpu" ? "iGPU " : "Card ") + gpuMemory(n.vram_mib), n.where === "igpu" ? "iGPU memory" : "Card memory", true) : ""}${n.ram_gb >= .5 ? stat("ram", "RAM " + n.ram_gb + " GB", "RAM", true) : ""}</span>` : "";
  return flowRow(n.id, {name:shown, kind:kindOf(n), state:n.state, owner:n.owner, clients:n.clients || [], stats, level:levelOf(keyOf(n))});
}
function ndWait(w){
  const key = "wait:" + w.id; NODES[key] = {...w, name:w.what || "Reservation", state:"waiting", why:`waiting for the ${w.type === "gpu" ? "GPU" : "RAM"}`};
  return flowRow(key, {name:w.what || "Reservation", kind:"box", state:"waiting", owner:w.owner, label:hhmm(w.since)});
}
function ndNext(x){
  NODES.next = {name:x.model, state:"next", owner:{kind:"auto", label:"Automatic"}, why:x.not_before ? `not before ${hhmm(x.not_before)}` : x.when};
  return flowRow("next", {name:x.model, kind:"chat", state:"next", owner:NODES.next.owner, label:x.not_before ? hhmm(x.not_before) : /quiet/.test(x.when) ? "When quiet" : "Next"});
}
function ndList(where, live){
  const ns = live.nodes.filter(n => where.includes(n.where)).map(ndRow);
  if(where.includes("rtx")) ns.push(...live.waiting.filter(w => w.type === "gpu").map(ndWait), ...(live.next ? [ndNext(live.next)] : []));
  if(where.includes("ram")) ns.push(...live.waiting.filter(w => w.type === "ram").map(ndWait));
  const off = where.includes("rtx") && live.guard !== true ? `<p class="alert">${svg(I.warn)}${live.guard === false ? "Automatic switching is off" : "The GPU arbiter is not answering"}</p>` : "";
  return off + (ns.join("") || `<p class="free">${svg(I.moon)}Free</p>`);
}
const ctxK = n => n >= 1024 ? Math.round(n / 1024) + "k" : String(n);
function libTile(m, kind, twin){
  const l = levelOf(m.key);
  NODES["lib:" + m.key] = {lib:m, kind, name:m.name};
  const name = m.name.replace(/[- ]?Uncensored/i, "").replace(/^Qwen-Image-/, "Qwen Image ").replace(/^EmbeddingGemma/, "Embedding Gemma").replace(/^(Qwen[\d.]+)-/, "$1 ") + (twin ? m.igpu ? " iGPU" : " GPU" : "");
  return `<button type="button" class="app ${m.on ? "on" : ""}" data-k="lib:${esc(m.key)}"${m.info && m.info.Use ? ` title="${esc(m.info.Use)}"` : ""} onclick="showNode(this.dataset.k)" aria-label="${esc(m.name)}, ${m.on ? "running" : "off"}${m.nc ? ", uncensored" : ""}${m.broken ? ", broken" : ""}${m.igpu ? ", on the iGPU" : ""}${l && l.level ? ", " + levelText(l) : ""}">
    ${tile(m.name, kind, m.on ? "on" : "off")}${m.broken ? `<i class="bdg warn" title="Broken">${svg(I.warn)}</i>` : ""}<span class="lbl">${esc(name)}</span>${m.on ? `<em class="run">running</em>` : ""}${l && l.level ? `<em class="lvl" title="${esc(levelText(l))}">level ${l.level}/5</em>` : ""}${m.nc ? `<em class="nc">uncensored</em>` : ""}${m.ctx ? `<em class="ctx" title="Context window: ${esc(Number(m.ctx).toLocaleString("en-GB"))} tokens">${esc(ctxK(m.ctx))} context</em>` : ""}</button>`;
}
let libOpen = new Set(["chat"]);
try{ const k = JSON.parse(localStorage.getItem("lib-open")); if(Array.isArray(k)) libOpen = new Set(k); }catch(e){}
function libHtml(groups){
  if(!groups.length) return "";
  const sorted = g => [...g.models].sort((a, b) => b.on - a.on || ((levelOf(b.key) || {}).level || 0) - ((levelOf(a.key) || {}).level || 0));
  return `<h2>Installed models</h2><div class="lib">` + groups.map(g => {
    const on = sorted(g).filter(m => m.on).map(m => m.name.replace(/[- ]?Uncensored/i, ""));
    return `<details class="lib-g ${esc(g.kind)}" data-lib="${esc(g.kind)}"${libOpen.has(g.kind) ? " open" : ""}><summary data-k="fold:${esc(g.kind)}">${svg(I[g.kind] || I.box)}<b>${esc(g.title)}</b><span class="n">${g.models.length} model${g.models.length > 1 ? "s" : ""}</span>${on.length ? `<span class="on">running: ${esc(on.join(", "))}</span>` : ""}</summary><div class="apps">${sorted(g).map(m => libTile(m, g.kind, g.models.some(x => x !== m && x.name === m.name))).join("")}</div></details>`; }).join("") + `</div>`;
}
document.addEventListener("toggle", e => {
  const d = e.target;
  if(!d.dataset || !d.dataset.lib || d.open === libOpen.has(d.dataset.lib)) return;
  libOpen[d.open ? "add" : "delete"](d.dataset.lib);
  try{ localStorage.setItem("lib-open", JSON.stringify([...libOpen])); }catch(err){}
}, true);
function setHtml(sel, html){
  const el = $(sel); if(!el || el._h === html) return;
  const k = el.contains(document.activeElement) && document.activeElement.dataset.k;
  el._h = html; el.innerHTML = html;
  if(k){ const b = el.querySelector(`[data-k="${CSS.escape(k)}"]`); if(b) b.focus({preventScroll:true}); }
}

let hwKey = "";
function renderHardware(h){
  const host = $("#hardware");
  if(!h || h.error){ host.innerHTML = `<p class="alert">${svg(I.warn)}${esc((h && h.error) || "hardware unavailable")}</p>`; hwKey = ""; return; }
  const key = gpuName();
  if(key !== hwKey){
    hwKey = key;
    host.innerHTML = hwBox("rtx", gpuName().replace(" (eGPU)", ""), "NVIDIA card, connected by the OCuLink cable")
      + `<div class="hw-bus" id="hw-bus"><span id="hw-link"></span></div>`
      + hwBox("shared", "RAM + iGPU", "Memory shared with the " + IGPU) + hwBox("cpu", "Processor", "Load of the cores");
    if(!$("#lib")) $("#groups").insertAdjacentHTML("afterend", `<div id="lib"></div>`);
  }
  const V = data && data.live;
  if(V && !V.error){
    NODES = {};
    setHtml("#nd-rtx", ndList(["rtx"], V));
    setHtml("#nd-shared", ndList(["igpu", "ram"], V));
    setHtml("#nd-cpu", ndList(["cpu"], V));
    setHtml("#lib", libHtml(V.library));
    const top = V.nodes.find(n => n.where === "rtx" && n.ram_gb >= .5);
    $("#hw-bus").classList.toggle("run", !!top && top.state === "working");
  } else if(V){
    const m = `<p class="alert">${svg(I.warn)}Live view unavailable: ${esc(V.error)}</p>`;
    setHtml("#nd-rtx", m); setHtml("#nd-shared", ""); setHtml("#nd-cpu", ""); setHtml("#lib", "");
  }
  hwUpdate(h, data && data.gpu);
}

function setCells(kind, share, tone, blue=0){
  const cs = document.querySelectorAll(`#box-${kind} .cell`), on = Math.round(cs.length * (share || 0)), b = Math.round(cs.length * blue);
  cs.forEach((c, i) => { c.setAttribute("class", "cell" + (i < b ? " blue" : i < on ? " on " + tone : "")); });
}
function hwUpdate(h, g){
  const L = h.link && !h.link.error ? h.link : null, bus = $("#hw-link");
  if(bus) setHtml("#hw-link", svg(I.cable) + (L ? `Card cable: PCIe ${esc(L.gen)} ×${esc(L.width)}` : "Card cable: PCIe ?"));
  if(bus && L) bus.title = `up to ${L.gbs} GB/s`;
  const box = $("#box-rtx");
  if(g && !g.error){
    const used = safeNum(g.mem_used), total = safeNum(g.mem_total), util = safeNum(g.util);
    const p = used != null && total > 0 ? used / total : null, pct = p == null ? null : Math.round(100 * p);
    setCells("rtx", p, hwTone(pct)); box.classList.toggle("busy", util > 4);
    countTo($("#hw-rtx-pct"), pct, v => Math.round(v) + "%");
    setHtml("#hw-rtx-sub", (pct == null ? stat("gpu", "?", "Card memory") : stat("gpu", `${mo(used * 1048576)} used`, "Card memory used", true)) + stat("bolt", `busy ${util ?? "?"}%`, "Card busy", true) + stat("temp", temp(g.temp), "Temperature"));
  }else if(g && g.error){
    setCells("rtx", 0, ""); box.classList.remove("busy");
    countTo($("#hw-rtx-pct"), null, () => "–");
    setHtml("#hw-rtx-sub", esc(g.error));
  }
  const r = h.ram && !h.ram.error ? h.ram : null;
  if(r){
    const top = ((data.live || {}).nodes || []).filter(n => n.where === "rtx" && n.ram_gb >= .5).sort((x, y) => y.ram_gb - x.ram_gb)[0];
    setCells("shared", r.pct / 100, hwTone(r.pct), top && r.total > 0 ? Math.min(1, top.ram_gb * 1e9 / r.total) : 0);
    countTo($("#hw-shared-pct"), r.pct, v => Math.round(v) + "%");
    setHtml("#hw-shared-sub", stat("ram", `RAM ${mo(r.used)}`, "RAM used", true) + (top ? `<span class="st" title="Held for the GPU model"><i class="qsw"></i>${esc(mo(top.ram_gb * 1e9))} for the GPU</span>` : ""));
  }else{
    setCells("shared", 0, ""); countTo($("#hw-shared-pct"), null, () => "–"); setHtml("#hw-shared-sub", "RAM unavailable");
  }
  const c = h.cpu && !h.cpu.error ? h.cpu : null;
  setCells("cpu", c && c.pct != null ? c.pct / 100 : 0, c ? hwTone(c.pct) : "");
  countTo($("#hw-cpu-pct"), c ? c.pct : null, v => Math.round(v) + "%");
  if(!c) setHtml("#hw-cpu-sub", esc((h.cpu && h.cpu.error) || "Processor unavailable"));
  else setHtml("#hw-cpu-sub", stat("cpu", `${c.ncpu} cores`, "Processor"));
}

const llamaItem = () => (data.groups || []).flatMap(g => g.items || []).find(i => i.id === "llama") || {};
const levelBars = l => `<div class="lv-b">${l.rows.map(r => `<div class="lv-r ${esc(r.kind)}"><span>${svg(r.kind === "speed" ? I.bolt : I.check)}${esc(r.label)}</span><i class="lv-t"><i style="width:${r.share == null ? 0 : Math.max(2, r.share * 100)}%"></i></i><b>${esc(r.text)}</b></div>`).join("")}</div>`;
const IO_IC = {text: "chat", image: "image", video: "video", audio: "sound", numbers: "embed"};
const IO_NOM = {text: "text", image: "image", video: "video", audio: "sound", numbers: "numbers"};
const ioIc = x => `<i class="m ${esc(x)}">${svg(I[IO_IC[x]] || I.box)}</i>`;
const ioList = l => (l || []).map(x => IO_NOM[x] || x).join(", ");
const ioChip = (l, cls, mot) => `<span class="io ${cls}${l.length > 3 ? " many" : ""}" title="${mot} ${esc(ioList(l))}">${l.map(ioIc).join("")}</span>`;
const ioRow = io => io && (io.in || []).length ? ioChip(io.in, "in", "Reads") + ioChip(io.out || [], "out", "Writes") : "";
function showNode(key){
  const x = NODES[key]; if(!x) return;
  const running = x.lib ? (data.live.nodes || []).find(n => x.lib.llama ? n.model === x.lib.llama : n.id === x.lib.key || (n.models || []).includes(x.lib.info.Model) || n.name === x.lib.name) : x;
  const id = x.lib ? x.lib.llama : x.model, n = running || {}, st = x.lib && !running ? (x.lib.on ? "ready" : "off") : n.state;
  const rows = [];
  const add = (ic, k, v) => v && rows.push(`<dt>${svg(I[ic])}${esc(k)}</dt><dd>${esc(v)}</dd>`);
  if(n.owner) rows.push(`<dt><span class="bub mini ${esc(n.owner.kind)}">${ownerIcon(n.owner)}</span>Started by</dt><dd>${esc(n.owner.label)}</dd>`);
  if(x.lib ? x.lib.nc : n.model && ((data.live.library || []).flatMap(g => g.models).find(m => m.llama === n.model) || {}).nc) rows.push(`<dt>${svg(I.open)}Version</dt><dd>Uncensored</dd>`);
  add("help", "Why", (n.models || []).length ? "" : n.why);
  add("pulse", "Answering", (n.clients || []).map(c => c.label).join(", "));
  add("image", "Generating", (n.models || []).length ? n.why : "");
  add("box", "Engine", n.engine);
  add("gpu", n.where === "igpu" ? "iGPU memory" : "Card memory", n.vram_mib ? gpuMemory(n.vram_mib) : "");
  add("ram", "RAM", n.ram_gb >= .1 ? n.ram_gb + " GB" : "");
  add("clock", "Since", n.since ? hhmm(n.since) : "");
  if(x.lib && x.lib.io){ add("book", "Reads", ioList(x.lib.io.in)); add("pen", "Writes", ioList(x.lib.io.out)); }
  for(const [k, v] of Object.entries(x.lib ? x.lib.info : {})) add({Model:"box", Use:"chat", Speed:"bolt", Size:"ram", Note:"warn", "Runs on":"cpu", "Workflow":"box", Command:"hand"}[k] || "box", k, v);
  const P = ((llamaItem().perf || {}).models || {})[id], fmt = v => Number(v).toLocaleString("en-GB");
  const perf = P && !P.error ? [["pen", "Writing", () => { const lo = Math.round(Math.min(...P.writing.prose)), hi = Math.round(Math.max(...P.writing.prose)); return hi - lo > 5 ? `${lo}-${hi}` : fmt(hi); }, "tok/s"], ["book", "Reading", () => fmt(Math.round(P.long.read_tok_s)), "tok/s"], ["box", "Context", () => fmt(Math.round(P.context / 1024)), "k"], ["check", "Accuracy", () => `${P.arith.ok}/${P.arith.n}`, ""]]
    .map(([ic, l, f, u]) => { try{ return `<div class="pf">${svg(I[ic])}<b>${esc(f())}</b><span>${esc(u)}</span><em>${esc(l)}</em></div>`; }catch(e){ return ""; } }).join("") : "";
  if(P && P.parallel && P.parallel.chats){ const ks = Object.keys(P.parallel.chats).map(Number).sort((a, b) => a - b), bk = String(ks[ks.length - 1]), bv = P.parallel.chats[bk];
    add("chat", "Parallel chats", `${bk} at once: ${bv.aggregate} tok/s total, ${bv.per_chat} tok/s each`); }
  const J = id ? esc(JSON.stringify(id)) : "", shut = "document.getElementById('hwdetail').close();";
  const btn = !id || !llamaItem().llama_info || llamaItem().llama_info.error ? "" : running ? `<button onclick="${shut}act('llama','unload',${J})">Unload</button>` : `<button class="primary" onclick="${shut}act('llama','load',${J})">Load</button>`;
  const kind = x.kind || (n.where ? kindOf(n) : ""), tab = levelOf(x.lib ? x.lib.key : keyOf(x)) ? "rank" : P ? "speed" : ["image", "video"].includes(kind) ? "gen" : "";
  const bench = tab ? `<button type="button" class="bench-btn" onclick="${shut}openBench('${tab}')">${svg(I.chart)}Benchmarks</button>` : "";
  const lv = levelOf(x.lib ? x.lib.key : x.id === undefined ? "" : keyOf(x));
  const level = !lv ? "" : lv.unrated ? `<p class="lv-none">${svg(I.rank)}No level: ${esc(lv.unrated.toLowerCase())}</p>` : `<section class="lv"><div class="lv-h">${gauge(lv, "big")}<span>Level <b>${lv.level}</b> of 5, against the other ${esc(lv.group)} models</span></div>${levelBars(lv)}${lv.why ? `<p class="sub">${esc(lv.why)}</p>` : ""}</section>`;
  const C = x.lib ? x.lib.ctx : ((data.live.library || []).flatMap(g => g.models).find(m => m.llama === n.model) || {}).ctx;
  const CL = x.lib ? x.lib.ctx_live : null;
  if(C) rows.unshift(`<dt>${svg(I.box)}Context</dt><dd>${esc(ctxK(C))} tokens (${esc(Number(C).toLocaleString("en-GB"))})${CL && CL !== C ? `, ${esc(ctxK(CL))} served now` : ""}</dd>`);
  else if(lv && lv.level && P && P.context) rows.unshift(`<dt>${svg(I.box)}Context</dt><dd>${Math.round(P.context / 1024)}k tokens</dd>`);
  const mInfo = id ? ((llamaItem().llama_info || {}).models || []).find(m => m.id === id) : null;
  const par = mInfo && mInfo.parallel && mInfo.parallel.options.length > 1 ? mInfo.parallel : null;
  const parBox = !par ? "" : (() => {
    const cur = par.current || {}, dis = busy.has("llama") ? "disabled" : "";
    const curOpt = par.options.find(o => o.np === cur.np && o.ctx === cur.ctx && !!o.kvu === !!cur.kvu);
    const btns = par.options.map(o => {
      const on = o.np === cur.np && o.ctx === cur.ctx && !!o.kvu === !!cur.kvu;
      const arg = `${id}:${o.np}:${o.kvu ? "kvu" : "split"}`;
      const click = on ? "" : ` onclick="${shut}act('llama','parallel',${esc(JSON.stringify(arg))})"`;
      return `<button type="button" role="radio" aria-checked="${on}" ${dis} aria-label="${esc(o.label)}, ${esc(o.sub)}"${click}><b>${esc(o.label)}</b><span>${esc(o.sub)}</span></button>`;
    }).join("");
    return `<section class="par-box"><div class="par-h"><span>${svg(I.chat)}Parallel chats</span><span class="par-sub">${esc(curOpt ? curOpt.sub : "")}</span></div><div class="seg" role="radiogroup" aria-label="Parallel chats for ${esc(mInfo.name)}" onkeydown="if(event.key==='ArrowRight'||event.key==='ArrowLeft'){const bs=[...this.querySelectorAll('button')];const i=bs.indexOf(document.activeElement);if(i>=0){event.preventDefault();bs[(i+(event.key==='ArrowRight'?1:-1)+bs.length)%bs.length].focus();}}">${btns}</div>${par.note ? `<p class="sub">${esc(par.note)}</p>` : ""}</section>`;
  })();
  const [word, ic] = st === "off" ? ["Off", "moon"] : ND_STATE[st] || [st, "help"];
  $("#hw-detail-title").textContent = (x.lib && x.lib.name) || n.name;
  $("#hw-detail-body").innerHTML = `<div class="fiche"><div class="fiche-h">${tile(x.lib ? x.lib.name : (n.models || [])[0] || n.name, x.kind || (n.where ? kindOf(n) : "box"), st === "off" ? "off" : st)}<span class="state-l ${esc(st)}">${svg(I[ic])}${esc(word)}</span>${btn}</div>`
    + level + (perf && !(lv && lv.level) ? `<div class="pfs">${perf}</div>` : "") + parBox + (rows.length ? `<dl class="fiche-dl">${rows.join("")}</dl>` : "") + bench + `</div>`;
  $("#hwdetail").showModal();
}

function countTo(el, to, fmt){
  if(!el) return;
  if(to == null){ el.textContent = "–"; return; }
  const from = el._v == null ? to : el._v;
  if(from === to || matchMedia("(prefers-reduced-motion:reduce)").matches){ el._v = to; el.textContent = fmt(to); return; }
  cancelAnimationFrame(el._raf);
  const t0 = performance.now();
  const step = t => { const k = Math.min(1, (t - t0) / 500), e = 1 - Math.pow(1 - k, 3), v = from + (to - from) * e;
    el._v = v; el.textContent = fmt(v);
    if(k < 1) el._raf = requestAnimationFrame(step); else { el._v = to; el.textContent = fmt(to); } };
  el._raf = requestAnimationFrame(step);
}

const ig_mem = (h, k) => ((h.igpu || {})[k] ?? null);

function showHardware(kind){
  const h = data && data.hardware; if(!h) return;
  const T = {rtx:gpuName(), shared:"RAM shared with the " + (CFG.igpu_label || "iGPU"), cpu:"Processor"};
  const g = (data && data.gpu) || {}, L = h.llama && !h.llama.error ? h.llama : null;
  const onGpu = k => (L ? L.running.filter(m => (m.gpu || "rtx") === k) : []);
  const list = (titre, arr) => arr.length ? [titre, ...arr.map(x => "  • " + x), ""] : [titre, "  (none)", ""];
  let L2 = [];
  if(kind === "rtx"){
    const meas = g.error
      ? [`Measurements unavailable: ${g.error}`, "The card and the model are still usable: only these measurements are missing."]
      : [`State: ${g.pstate || "?"} · ${temp(g.temp)} · card busy at ${safeText(g.util, "%")}`,
         `Card memory: ${gpuMemory(g.mem_used)} / ${gpuMemory(g.mem_total)}`];
    L2.push(...meas);
    const lk = h.link && !h.link.error ? h.link : null;
    L2.push(lk
      ? `PCIe link: Gen${lk.gen} ×${lk.width}, up to ${Number.isFinite(Number(lk.gbs)) ? lk.gbs + " GB/s" : "speed unavailable"}`
        + (lk.gen_now && lk.gen_now !== lk.gen ? ` (when idle, the current speed of Gen${lk.gen_now} is normally lower)` : "")
      : `PCIe link: unavailable (${(h.link && h.link.error) || "cannot be measured"})`);
    L2.push("");
    L2 = L2.concat(list("Models loaded on this card:", onGpu("rtx").map(m => `${m.name} (${m.id})`)));
    L2 = L2.concat(list("Memory per program:", (g.procs||[]).map(p => `${p.name}: ${gpuMemory(p.mem)} (pid ${p.pid})`)));
  } else if(kind === "shared"){
    const r = h.ram || {}, ig = h.igpu || {};
    L2.push(r.error || r.total == null ? `RAM: ${r.error || "measurement unavailable"}` : `${mo(r.used)} used of ${mo(r.total)} (${r.pct}% of physical RAM)`);
    for(const n of ((data.live || {}).nodes || []).filter(n => n.where === "rtx" && n.ram_gb >= .5)) L2.push(`${n.name}: ${mo(n.ram_gb * 1e9)} of it, held for the GPU`);
    L2.push(`${CFG.igpu_label || "iGPU"}: GTT ${mo(ig.gtt_used)} / ${mo(ig.gtt_total)} · display reserve ${mo(ig.vram_used)} / ${mo(ig.vram_total)} · busy at ${safeText(ig.util, "%")}`);
    if(r.swap_total != null) L2.push(`Swap: ${mo(r.swap_used)} / ${mo(r.swap_total)}`);
    L2.push("");
    L2 = L2.concat(list("Models loaded on the iGPU:", onGpu("igpu").map(m => `${m.name} (${m.id})`)));
    L2 = L2.concat(list("Biggest memory users:", (h.procs||[]).map(p => `${p.name}: ${mo(p.rss)} · ${p.cpu}% of one CPU core`)));
  } else {
    const c = h.cpu || {};
    if(c.error || c.ncpu == null) L2.push(`Processor: ${c.error || "measurement unavailable"}`);
    else {
      L2.push(`Usage: ${c.pct == null ? "measuring…" : c.pct + "%"} · ${c.ncpu} cores`);
      L2.push(`Load: ${c.load1} / ${c.load5} / ${c.load15} (1, 5 and 15 min)`);
    }
    L2.push("");
    L2 = L2.concat(list("Biggest users:", (h.procs||[]).map(p => `${p.name}: ${mo(p.rss)} · ${p.cpu}% of one CPU core`)));
  }
  $("#hw-detail-title").textContent = T[kind] || "Hardware";
  const targetGpu = kind === "shared" ? "igpu" : kind;
  const loadable = (L && (kind === "rtx" || kind === "shared"))
    ? L.models.filter(m => (m.gpu || "rtx") === targetGpu)
    : [];
  const running = L ? new Set(L.running.map(m => m.id)) : new Set();
  $("#hw-detail-body").innerHTML = `<pre class="hw-pre">${esc(L2.join("\n"))}</pre>`
    + (loadable.length ? `<div class="hw-chips hw-load">` + loadable.map(m => running.has(m.id)
        ? `<button onclick="document.getElementById('hwdetail').close();act('llama','unload',${esc(JSON.stringify(m.id))})">Unload ${esc(m.name)}</button>`
        : `<button class="primary" onclick="document.getElementById('hwdetail').close();act('llama','load',${esc(JSON.stringify(m.id))})">Load ${esc(m.name)}</button>`).join("") + `</div>` : "");
  $("#hwdetail").showModal();
}

const TABS = [["rank","rank","Ranking"],["speed","bolt","Speed"],["quality","check","Quality"],["gen","image","Images & video"],["log","up","Upgrades"],["all","list","All numbers"]];
// chart order and colours: [[model id, "s1"]], by default every measured model
const series = M => CFG.series || Object.keys(M).map((k, i) => [k, "s" + (i % 3 + 1)]);
const fmtN = n => n == null ? "–" : Number(n).toLocaleString("en-GB", {maximumFractionDigits:1});
const rngN = v => { if(!v || !v.length) return "–"; const a = Math.min(...v), b = Math.max(...v); return a === b ? fmtN(a) : `${fmtN(a)}-${fmtN(b)}`; };
let benchTab = "rank";
function openBench(tab){
  benchTab = tab || benchTab;
  const d = $("#bench"); renderBench(); if(!d.open) d.showModal();
  $("#bt-" + benchTab).focus({preventScroll:true}); $("#bt-" + benchTab).scrollIntoView({block:"nearest", inline:"nearest"});
}
function renderBench(){
  $("#bench-tabs").innerHTML = TABS.map(([k, ic, t]) => `<button type="button" role="tab" id="bt-${k}" aria-selected="${k === benchTab}" aria-label="${esc(t)}" title="${esc(t)}" tabindex="${k === benchTab ? 0 : -1}" onclick="openBench('${k}')">${svg(I[ic])}<span>${esc(t)}</span></button>`).join("");
  const body = $("#bench-body"), P = llamaItem().perf, G = ((data.groups || []).flatMap(g => g.items || []).find(i => i.gen) || {}).gen;
  body.setAttribute("aria-labelledby", "bt-" + benchTab);
  const bad = (x, w) => `<p class="alert">${svg(I.warn)}${esc(w)} unreadable${x && x.error ? ": " + esc(x.error) : ""}</p>`;
  body.innerHTML = benchTab === "rank" ? rankTab() : benchTab === "gen" ? (G && !G.error ? genTab(G) : bad(G, "Model list")) : !P || P.error ? bad(P, "Benchmarks") : {speed:speedTab, quality:qualityTab, log:logTab, all:allTab}[benchTab](P);
  if(!body.textContent.trim()) body.innerHTML = `<p class="sub">Nothing measured yet.</p>`;
  body.scrollTop = 0;
}
document.addEventListener("keydown", e => {
  if(!e.target.closest || !e.target.closest("#bench-tabs") || !["ArrowLeft","ArrowRight"].includes(e.key)) return;
  e.preventDefault();
  const i = TABS.findIndex(t => t[0] === benchTab) + (e.key === "ArrowRight" ? 1 : -1);
  openBench(TABS[(i + TABS.length) % TABS.length][0]);
});
function rankTab(){
  const V = data.live || {}, L = V.levels || {}, lib = V.library || [];
  const groups = lib.map(g => ({g, ms:g.models.filter(m => L[m.key]).sort((a, b) => (L[b.key].level || 0) - (L[a.key].level || 0))})).filter(x => x.ms.some(m => L[m.key].level));
  if(!groups.length) return `<p class="free">${svg(I.moon)}No levels: none configured, or the file is unreadable</p>`;
  return `<p class="sub">Levels compare the models of one use, measured on this machine: quality first, then speed (a fast wrong answer earns little). The best of each use gets 5.</p>` + groups.map(({g, ms}) => {
    const twin = m => g.models.some(x => x !== m && x.name === m.name) ? m.igpu ? " iGPU" : " GPU" : "";
    return h3(g.kind, g.title) + `<ol class="rank">${ms.map(m => { const l = L[m.key];
      return `<li class="${l.level ? "" : "off"}">${tile(m.name, g.kind, m.on ? "on" : "")}<div class="rk-n"><b>${esc(m.name + twin(m))}</b>${l.level ? `<span class="rk-l">${gauge(l, "big")}${l.level}</span>` : `<span class="gr">${esc(l.unrated)}</span>`}${l.why ? `<span class="gr">${esc(l.why)}</span>` : ""}</div>${l.level ? levelBars(l) : ""}</li>`; }).join("")}</ol>` + (ms.find(m => L[m.key].source) ? `<p class="sub">Source: ${esc(L[ms.find(m => L[m.key].source).key].source)}</p>` : ""); }).join("");
}
const shortName = n => (n || "").replace(/ \(.*\)$/, "").replace(/ uncensored$/i, "").replace(/^Qwen(\d+(?:\.\d+)?)-(\d+B)(?:-A\d+B)?/i, "Qwen$1 $2").replace(/ 180B$| 95B$| 2 Mini$/, "");
function speedTab(P){
  const M = P.models || {}, ids = series(M).filter(([k]) => M[k]);
  if(!ids.length) return `<p class="free">${svg(I.moon)}No measurement yet</p>`;
  const mean = v => v && v.length ? v.reduce((a, b) => a + b, 0) / v.length : null;
  const CH = [["pen","Prose","tok/s",0,m=>mean(m.writing.prose),m=>rngN(m.writing.prose)],["hand","Code","tok/s",0,m=>mean(m.writing.code),m=>rngN(m.writing.code)],
    ["list","Short JSON","tok/s",0,m=>mean(m.writing.tri),m=>rngN(m.writing.tri)],["book","Reading a long text","tok/s",0,m=>m.long.read_tok_s],
    ["box","Context","k tokens",0,m=>Math.round(m.context / 1024)],["check","40 multiplications","right",0,m=>m.arith.ok,m=>`${m.arith.ok}/${m.arith.n}`],
    ["pulse","Agent session, 11 requests","s",1,m=>m.agent.total_s],["clock","First 28k prompt","s",1,m=>m.agent.first_s],["load","Load time","s",1,m=>m.load_s],["ram","RAM held","GB",1,m=>m.ram_gb]];
  const get = (f, m) => { try{ const v = f(m); return v == null || Number.isNaN(v) ? null : v; }catch(e){ return null; } };
  const legend = `<div class="legend">${ids.map(([k, c]) => `<span class="lg ${c}"><i></i>${modelIcon(M[k].name, "chat")}<b>${esc(M[k].name || k)}</b>${gauge(levelOf("llama:" + k))}${M[k].stale ? `<span class="state partial">outdated</span>` : ""}${M[k].error ? `<span class="state failed">last run failed</span>` : ""}</span>`).join("")}</div>`;
  const chart = ([ic, t, u, low, f, txt]) => {
    const vs = ids.map(([k]) => get(f, M[k])), max = Math.max(...vs.filter(v => v != null), 0), best = low ? Math.min(...vs.filter(v => v != null)) : max;
    return `<figure class="bar-c"><figcaption>${svg(I[ic])}<b>${esc(t)}</b><span>${esc(u)}${low ? ", lower is better" : ""}</span></figcaption>` + ids.map(([k, c], i) => {
      const v = vs[i], label = v == null ? "–" : txt ? get(txt, M[k]) : fmtN(v);
      return `<div class="bar ${c} ${v != null && v === best ? "best" : ""}" title="${esc(M[k].name)}: ${esc(label)} ${esc(u)}"><span class="bn">${esc(shortName(M[k].name).replace(/ \(.*\)$/, "").replace(/ uncensored$/, ""))}</span><span class="bt"><i style="width:${v == null || !max ? 0 : Math.max(1.5, 100 * v / max)}%"></i></span><span class="bv">${esc(label)}</span></div>`; }).join("") + `</figure>`; };
  const parKs = ids.flatMap(([k]) => M[k].parallel ? Object.keys((M[k].parallel || {}).chats || {}) : []);
  const maxPar = parKs.length ? Math.max(...parKs.map(Number)) : 0;
  const parChart = maxPar > 1 ? [["chat", `Parallel chats (${maxPar} at once, aggregate)`, "tok/s", 0, m => { const c = m.parallel && m.parallel.chats; return c && c[String(maxPar)] ? c[String(maxPar)].aggregate : null; }]] : [];
  return legend + `<div class="bars">${CH.concat(parChart).map(chart).join("")}</div><details class="sub bench-note"><summary>${svg(I.clock)}Measured ${ids.map(([k]) => `${esc(shortName(M[k].name))} ${esc((M[k].measured || "").slice(0, 10))}`).join(" · ")}</summary>Same benchmark for every model, through llama-swap.</details>`;
}
const tbl = (head, rows) => `<div class="perf-scroll"><table class="perf-t">${head ? `<thead><tr>${head.map(h => `<th>${esc(h)}</th>`).join("")}</tr></thead>` : ""}<tbody>${rows}</tbody></table></div>`;
const h3 = (ic, t, s) => `<h3>${svg(I[ic])}${esc(t)}${s ? `<span>${esc(s)}</span>` : ""}</h3>`;
function qualityTab(P){
  const M = P.models || {}, Q = P.quality, ic = t => /web|brain/i.test(t) ? "page" : /image/i.test(t) ? "image" : "hand";
  return Q ? h3("check", "Language models") + tbl(["Test", ...Q.columns.map(k => (M[k] && M[k].name) || k)], Q.rows.map(r => `<tr><th scope="row"><span class="ti">${svg(I[ic(r[0])])}${esc(r[0])}</span></th>${r.slice(1).map(v => `<td>${esc(v)}</td>`).join("")}</tr>`).join("")) + `<p class="sub">${esc(Q._note || "")}</p>` : "";
}
function genTab(G){
  const card = (m, kind, nc) => { const [v, rest] = (m.speed || "").split(/ per (.*)/s);
    return `<li class="gen-c ${m.installed ? "" : "off"}">${tile(m.name, kind, "")}<div><b>${esc(m.name)}</b>${gauge(levelOf("comfy:" + (m.id || "")))}${m.role ? `<span class="gr">${esc(m.role)}</span>` : ""}`
      + (m.speed ? `<span class="gs"><b>${esc(v)}</b>${rest ? ` per ${esc(rest)}` : ""}</span>` : "")
      + `<span class="sts">${m.size_gb ? stat("ram", m.size_gb + " GB", "Size") : ""}${m.comfy_gen ? stat("hand", m.comfy_gen, "Command name") : ""}${m.workflow ? stat("box", m.workflow, "Workflow") : ""}${nc ? stat("open", "uncensored", "Version") : m.uncensored && !(m.uncensored.files || []).length ? stat("lock", `uncensored: ${m.uncensored.name}`, "Version") : ""}${m.installed ? "" : stat("warn", m.downloading ? "downloading" : "not installed", "State")}</span>`
      + (m.note ? `<details><summary>${svg(I.help)}Notes</summary><p>${esc(m.note)}</p></details>` : "") + `</div></li>`; };
  return G.groups.map(g => { const kind = /video/i.test(g.title) ? "video" : "image";
    return h3(kind, g.title) + `<ul class="gens">${g.models.map(m => card(m, kind) + (m.uncensored && (m.uncensored.files || []).length ? card(m.uncensored, kind, true) : "")).join("")}</ul>`; }).join("")
    + `<p class="sub">Measured ${esc(G.measured || "")} on ${esc(CFG.gpu_label || "this GPU")}. Shared: ${(G.shared || []).map(x => `${esc(x.name)} (${esc(x.size_gb)} GB${x.installed ? "" : ", missing"})`).join(" · ")}${G.hint ? ". " + esc(G.hint) : ""}</p>`;
}
function logTab(P){
  const G = P.gates, mark = t => /^rejected/.test(t) ? ["warn", "bad"] : /^accepted/.test(t) ? ["check", "ok"] : ["clock", ""];
  return h3("up", "Upgrade log") + `<ul class="log">${(P.updates || []).map(u => { const [ic, c] = mark(u[2]); return `<li class="${c}">${svg(I[ic])}<time>${esc(u[0])}</time><div><b>${esc(u[1])}</b><span>${esc(u[2])}</span></div></li>`; }).join("")}</ul>`
    + (G ? h3("lock", "Upgrade gate") + tbl(null, G.rows.map(r => `<tr><th scope="row">${esc(r[0])}</th><td>${esc(r[1])}</td></tr>`).join("")) + `<p class="sub">${esc(G._note || "")}</p>` : "");
}
function allTab(P){
  const M = P.models || {}, ids = series(M).map(([k]) => k).filter(k => M[k]), fmt = fmtN, rng = rngN;
  const cell = (m, f) => { try{ const v = f(m); return v == null || v === "" ? "–" : v; }catch(e){ return "–"; } };
  const ROWS = [
    ["Writing: prose (tok/s)", m=>rng(m.writing.prose)], ["Writing: code (tok/s)", m=>rng(m.writing.code)],
    ["Writing: short JSON answer (tok/s)", m=>rng(m.writing.tri)],
    ["Reading a new long text (tok/s)", m=>`${fmt(m.long.read_tok_s)} (${fmt(m.long.prompt_tokens)} tok, ${m.long.ttft_s} s)`],
    ["Writing its summary (tok/s)", m=>rng(m.long_writing)],
    ["Agent session: 11 requests, total (s)", m=>fmt(m.agent.total_s)],
    ["  first 28k prompt (s)", m=>`${m.agent.first_s}`], ["  each ~430 tokens added (s, median / max)", m=>`${m.agent.append_median_s} / ${m.agent.append_max_s}`],
    ["Accuracy: 40 multiplications", m=>`${m.arith.ok}/${m.arith.n}`],
    ["Thinking despite effort none (chars)", m=>m.reasoning_chars ? fmt(m.reasoning_chars) : "none"],
    ["Parallel chats: aggregate tok/s (per chat)", m=>m.parallel ? Object.entries(m.parallel.chats || {}).map(([n, v]) => `${n}: ${fmt(v.aggregate)} (${fmt(v.per_chat)})`).join(" · ") : null],
    ["Load time (s)", m=>fmt(m.load_s)], ["Peak VRAM (GB)", m=>m.vram_peak_gb], ["RAM held (GB)", m=>m.ram_gb],
    ["  + model file in page cache (GB, freeable)", m=>m.ram_file_gb],
    ["Context (tokens)", m=>fmt(m.context)], ["Measured", m=>m.measured],
  ];
  const head = ids.map(k => `<th>${esc(M[k].name || k)}<span class="sub perf-role">${esc(M[k].role || "")}</span>${M[k].stale ? `<span class="state partial">outdated</span>` : ""}${M[k].error ? `<span class="state failed">last run failed</span>` : ""}</th>`).join("");
  const main = `<div class="perf-scroll"><table class="perf-t"><thead><tr><th>Measure</th>${head}</tr></thead><tbody>`
    + ROWS.map(([l, f]) => `<tr><th scope="row"${l.startsWith("  ") ? ' class="perf-sub"' : ""}>${esc(l.trim())}</th>${ids.map(k => `<td>${esc(cell(M[k], f))}</td>`).join("")}</tr>`).join("") + `</tbody></table></div>`;
  return main + h3("box", "Setup and raw numbers") + ids.map(k => { const m = M[k], env = Object.entries(m.env || {}).filter(([n]) => !n.startsWith("LD_")).map(([n, v]) => `${n}=${v}`).join(" ");
    return `<details class="perf-model"><summary>${esc(m.name || k)}</summary><dl class="perf-dl">`
      + [["Engine", `${m.engine || ""} ${m.engine_dir || ""}${m.commit ? " · commit " + m.commit : ""}`], ["Model file", `${m.model_file || ""} (${m.size_gb} GB)`],
         ["Quantization", m.quant], ["Speculative decoding", m.speculative || "none"], ["Pack", m.pack], ["Settings", env],
         ["Wrong multiplications", (m.arith && m.arith.wrong || []).map(w => String(w).split(" [")[0]).join(", ") || "none"],
         ["Agent turns (prompt tokens → seconds to first token)", (m.agent && m.agent.turns || []).map(t => `${fmt(t.prompt)}→${t.ttft}`).join(" · ")],
         ["Last error", m.error], ["Config fingerprint", m.fingerprint + (m.stale ? " (changed since: re-measure)" : "")]]
        .filter(([, v]) => v).map(([n, v]) => `<dt>${esc(n)}</dt><dd>${esc(String(v))}</dd>`).join("") + `</dl></details>`; }).join("");
}

function aiExtra(it, dis, p){
  let extra = "";
  const L = it.llama_info;
  if(L && !L.error){
    const up = new Map(L.running.map(m=>[m.id, m.state]));
    const GPUS = [["rtx",gpuName()],["igpu",CFG.igpu_label || "iGPU"]];
    const line = m => {if(m.gpu==="auto") return `<div class="mrow"><span class="mname">${esc(m.name)} <span class="sub">${esc(m.id)}</span></span></div>`;
      const st = up.get(m.id), on = !!st, mine = p && p.arg === m.id;
      return `<div class="mrow"><span class="dot ${on?"active":"inactive"}"></span><span class="mname">${esc(m.name)}${on&&st!=="ready"?` <span class="sub">${esc(STATE_LABEL[st]||st)}</span>`:""}</span>
        ${on?`<button ${dis} aria-label="Unload ${esc(m.name)}" onclick="act('${it.id}','unload',${esc(JSON.stringify(m.id))})">${mine?"Unloading…":"Unload"}</button>`
            :`<button class="primary" ${dis} aria-label="Load ${esc(m.name)}" onclick="act('${it.id}','load',${esc(JSON.stringify(m.id))})">${mine?"Loading…":"Load"}</button>`}</div>`};
    const autos = L.models.filter(m => m.gpu === "auto"), ak = "auto:" + it.id;
    const E = L.egpu && !L.egpu.error ? L.egpu : null, H = hhmm;
    const NOM = {...(E && E.slots || {}), none:"nothing"};
    const rest = Object.entries(E && E.rest || {}).map(([k, r]) => r.why || `${NOM[k] || k} resting`);
    const pin = E && (E.pin || rest.length) ? `<div class="gpu-block"><div class="mrow pinrow">${svg(I[E.pin?"pin":"moon"])}<span class="mname">${E.pin?`${esc(NOM[E.pin.slot]||E.pin.slot)}${E.pin.until?` until ${H(E.pin.until)}`:" pinned"}`:esc(rest[0])}</span><button class="primary" ${dis} onclick="act('${it.id}','auto')">Back to automatic</button></div></div>` : "";
    const arbiter = E ? `<div class="gpu-block"><div class="gpu-title">GPU arbiter (egpu)</div>`
      + `<p class="sub">Target: ${esc(NOM[E.wanted]||E.wanted||"left as is")} · ${esc(E.reason||"")} · ${esc(String(E.ram_gb))} GB of RAM available${E.daemon?"":" · daemon stopped"}</p>`
      + (E.leases||[]).map(b=>`<p class="sub">${esc(b.type==="gpu"?"GPU":"RAM")} reservation: ${esc(((data.live||{}).leases||{})[b.id]||b.id)}, ${b.granted?"granted":"waiting"} since ${H(b.start)}</p>`).join("")
      + rest.filter(w => !(E.reason||"").includes(w)).map(w => `<p class="sub">${esc(w)}</p>`).join("")
      + `</div>` : "";
    const mk = "models:" + it.id;
    extra = pin + `<details class="gpu-block perf" data-k="${mk}"${openK.has(mk)?" open":""}><summary class="gpu-title">${svg(I.chat)}Load by hand (${L.models.length - autos.length})</summary>`
      + arbiter + GPUS.map(([g,label])=>{const ms = L.models.filter(m=>(m.gpu||"rtx")===g);
      return ms.length?`<div class="gpu-block"><div class="gpu-title">${esc(label)}</div>${ms.map(line).join("")}</div>`:""}).join("")
      + (autos.length ? `<details class="gpu-block auto" data-k="${ak}"${openK.has(ak)?" open":""}><summary class="gpu-title">Automatic names (${autos.length})</summary>`
        + `<p class="sub auto-why">Each one points to the model already loaded, on the GPU or the iGPU.</p>${autos.map(line).join("")}</details>` : "")
      + `<span class="sub">Loading a model unloads the ones that do not fit with it .</span></details>`;
  } else if(L) extra = `<span class="sub">API unreachable</span>`;
  return extra;
}

window.HOOKS = {
  top(d){
    if(!$("#bench-open")) $("#theme").insertAdjacentHTML("beforebegin", `<button type="button" class="bench-btn" id="bench-open" onclick="openBench('rank')">${svg(I.chart)}<span>Benchmarks</span></button>`);
    renderHardware(d.hardware);
  },
  extra: aiExtra,
  phrases: {load:"Load the model", unload:"Unload the model", auto:"Back to automatic", parallel:"Change parallel chats"},
};
