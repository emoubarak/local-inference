/* Theme-matched picker: replaces native selects. Keyboard: Enter/Space/ArrowDown/ArrowUp open,
   arrows/Home/End move, Enter/Space pick, Escape closes and returns focus, Tab closes. */
(function () {
  "use strict";
  const PK = new Map();
  let pkSeq = 0, pkMenu = null, pkAnchor = null, pkHot = -1;
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const CHEV = '<svg class="i" viewBox="0 0 24 24" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>';

  const pkNorm = opts => (opts || []).map(o => Array.isArray(o)
    ? { v: String(o[0] ?? ""), l: String(o[1] ?? "") }
    : { v: String(o.v ?? ""), l: String(o.l ?? ""), g: o.g, d: !!o.d, dot: o.dot, title: o.title });
  const pkLabel = st => { const o = st.opts.find(x => x.v === st.v); return o ? o.l : (st.ph || ""); };
  const pkStep = (opts, hot, key) => {
    const enabled = opts.map((o, i) => (o.d ? -1 : i)).filter(i => i >= 0);
    if (!enabled.length) return -1;
    if (key === "Home") return enabled[0];
    if (key === "End") return enabled[enabled.length - 1];
    const cur = enabled.indexOf(hot);
    if (cur < 0) return key === "ArrowUp" ? enabled[enabled.length - 1] : enabled[0];
    const delta = key === "ArrowUp" ? -1 : 1;
    return enabled[(cur + delta + enabled.length) % enabled.length];
  };
  const pkInner = st => `<span class="pv">${esc(pkLabel(st))}</span>${CHEV}`;

  function pkBind(el) {
    if (el._pk) return;
    el._pk = 1;
    if (!el.hasAttribute("tabindex")) el.tabIndex = 0;
    if (!el.getAttribute("aria-label") && el.id) {
      const lb = document.querySelector(`label[for="${el.id}"]`);
      if (lb) el.setAttribute("aria-label", lb.textContent.trim());
    }
    Object.defineProperty(el, "value", {
      configurable: true,
      get() { return PK.get(el.dataset.pick)?.v; },
      set(x) { const st = PK.get(el.dataset.pick); if (!st) return; st.v = String(x ?? ""); pkPaint(el, st); },
    });
  }
  function pkPaint(el, st) { el.innerHTML = pkInner(st); }
  function pkStore(id, opts, val, o = {}) {
    const st = PK.get(id) || {};
    st.opts = pkNorm(opts);
    if (val === undefined || val === null) { const f = st.opts.find(x => !x.d); val = f ? f.v : ""; }
    st.v = String(val);
    if ("cb" in o) st.cb = o.cb;
    if (o.ph !== undefined) st.ph = o.ph;
    PK.set(id, st);
    return st;
  }
  function pkSet(id, opts, val, o = {}) {
    const st = pkStore(id, opts, val, o);
    const el = document.querySelector(`.pick[data-pick="${id}"]`);
    if (el) {
      st.el = el; pkBind(el); pkPaint(el, st);
      if (o.disabled) el.setAttribute("aria-disabled", "true"); else el.removeAttribute("aria-disabled");
    }
    return st;
  }
  function pkHTML(opts, val, o = {}) {
    const id = o.id || ("pk" + (++pkSeq));
    const st = pkStore(id, opts, val, { cb: o.cb, ph: o.ph });
    const cls = ["pick", o.sm ? "sm" : "", o.cls || ""].filter(Boolean).join(" ");
    return `<div class="${esc(cls)}" data-pick="${esc(id)}"${o.id ? ` id="${esc(id)}"` : ""} tabindex="0" role="combobox" aria-haspopup="listbox" aria-expanded="false"${o.disabled ? ' aria-disabled="true"' : ""}${o.title ? ` title="${esc(o.title)}"` : ""}${o.label ? ` aria-label="${esc(o.label)}"` : ""}${o.attrs ? " " + o.attrs : ""}><span class="pv">${esc(pkLabel(st))}</span>${CHEV}</div>`;
  }
  function pkScan(root = document) {
    for (const el of (root.querySelectorAll?.(".pick[data-pick]") || [])) {
      const id = el.dataset.pick;
      let st = PK.get(id);
      if (!st) { st = { opts: [], v: "" }; PK.set(id, st); }
      st.el = el; pkBind(el);
      if (!el.querySelector(".pv")) pkPaint(el, st);
    }
  }
  function pkCloseMenu() {
    if (pkMenu) { pkMenu.remove(); pkMenu = null; }
    if (pkAnchor) {
      pkAnchor.setAttribute("aria-expanded", "false");
      const sv = pkAnchor.querySelector("svg.i");
      if (sv) sv.classList.remove("chevup");
      pkAnchor = null;
    }
  }
  function pkPosition() {
    if (!pkMenu || !pkAnchor) return;
    const r = pkAnchor.getBoundingClientRect(), mw = pkMenu.offsetWidth, mh = pkMenu.offsetHeight;
    const left = Math.max(8, Math.min(r.left, innerWidth - mw - 8));
    let top = r.bottom + 6;
    if (top + mh > innerHeight - 8 && r.top - mh - 6 >= 8) top = r.top - mh - 6;
    pkMenu.style.left = left + "px";
    pkMenu.style.top = Math.max(8, top) + "px";
  }
  function openPick(el) {
    const id = el.dataset.pick, st = PK.get(id);
    if (!st || el.getAttribute("aria-disabled") === "true") return;
    if (pkMenu && pkAnchor === el) { pkCloseMenu(); return; }
    pkCloseMenu();
    pkAnchor = el;
    el.setAttribute("aria-expanded", "true");
    const sv = el.querySelector("svg.i");
    if (sv) sv.classList.add("chevup");
    const m = document.createElement("div");
    m.id = "pickMenu"; m.setAttribute("role", "listbox"); m.tabIndex = -1;
    m.innerHTML = st.opts.map((o, i) => {
      const p = i ? st.opts[i - 1] : null;
      const g = o.g && (!p || p.g !== o.g) ? `<p class="pgrp">${esc(o.g)}</p>` : "";
      return `${g}<button type="button" class="popt" role="option" data-i="${i}" aria-selected="${o.v === st.v}"${o.d ? " disabled" : ""}${o.title ? ` title="${esc(o.title)}"` : ""}>${o.dot !== undefined ? `<span class="pdot ${esc(o.dot)}"></span>` : ""}<span class="ptxt">${esc(o.l)}</span></button>`;
    }).join("") || '<p class="pempty">No option</p>';
    document.body.append(m); pkMenu = m;
    const r = el.getBoundingClientRect();
    m.style.minWidth = Math.min(Math.max(r.width, 170), innerWidth - 16) + "px";
    pkHot = st.opts.findIndex(o => !o.d && o.v === st.v);
    if (pkHot < 0) pkHot = st.opts.findIndex(o => !o.d);
    pkHotPaint(); pkPosition(); m.focus({ preventScroll: true });
    m.addEventListener("click", e => {
      const b = e.target.closest(".popt");
      if (!b || b.disabled) return;
      const o = st.opts[+b.dataset.i];
      if (o && !o.d) pkChoose(id, o.v);
    });
    m.addEventListener("mousedown", e => e.preventDefault());
  }
  function pkHotPaint() {
    if (!pkMenu) return;
    pkMenu.querySelectorAll(".popt").forEach(b => {
      const on = +b.dataset.i === pkHot;
      b.classList.toggle("hot", on);
      if (on) b.scrollIntoView?.({ block: "nearest" });
    });
  }
  function pkHotMove(key) {
    if (!pkMenu || !pkAnchor) return;
    const st = PK.get(pkAnchor.dataset.pick);
    if (!st) return;
    pkHot = pkStep(st.opts, pkHot, key);
    pkHotPaint();
  }
  function pkChoose(id, v) {
    const st = PK.get(id);
    if (!st) return;
    st.v = String(v);
    pkCloseMenu();
    for (const el of document.querySelectorAll(`.pick[data-pick="${id}"]`)) { pkPaint(el, st); }
    if (st.cb) { try { st.cb(st.v); } catch (e) { console.error(e); } }
    else { document.querySelector(`[data-pick="${id}"]`)?.dispatchEvent(new Event("change", { bubbles: true })); }
  }

  if (typeof document !== "undefined") {
    document.addEventListener("click", e => {
      const el = e.target.closest?.(".pick[data-pick]");
      if (el && !el.closest("#pickMenu")) { e.preventDefault(); e.stopPropagation(); openPick(el); return; }
      if (pkMenu && !e.target.closest?.("#pickMenu")) pkCloseMenu();
    }, true);
    document.addEventListener("keydown", e => {
      if (pkMenu) {
        if (e.key === "ArrowDown" || e.key === "ArrowUp" || e.key === "Home" || e.key === "End") {
          e.preventDefault(); e.stopPropagation(); pkHotMove(e.key);
        } else if (e.key === "Enter" || e.key === " ") {
          e.preventDefault(); e.stopPropagation();
          if (pkHot >= 0 && pkAnchor) {
            const st = PK.get(pkAnchor.dataset.pick);
            const o = st?.opts[pkHot];
            if (o && !o.d) pkChoose(pkAnchor.dataset.pick, o.v);
          }
        } else if (e.key === "Escape") {
          e.preventDefault(); e.stopPropagation();
          const a = pkAnchor; pkCloseMenu(); a?.focus?.();
        } else if (e.key === "Tab") { pkCloseMenu(); }
        return;
      }
      if (e.key === "Enter" || e.key === " " || e.key === "ArrowDown" || e.key === "ArrowUp") {
        const el = e.target.closest?.(".pick[data-pick]");
        if (el && e.target === el) { e.preventDefault(); e.stopPropagation(); openPick(el); }
      }
    }, true);
    addEventListener("resize", () => pkCloseMenu());
    document.addEventListener("scroll", e => { if (pkMenu && e.target !== pkMenu) pkCloseMenu(); }, true);
  }
  Object.assign(globalThis, { pkSet, pkHTML, pkScan, pkCloseMenu });
  if (typeof module !== "undefined" && module.exports) module.exports = { pkNorm, pkLabel, pkStep };
})();
