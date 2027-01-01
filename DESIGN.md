---
name: local-inference
mode: operate
design_system: "Harness Design System v2.1 — Monochrome Precision (Open Canvas)"
colors:
  bg-canvas: { light: "#fcfcfc", dark: "#09090b" }
  bg-surface: { light: "#f1f1f2", dark: "#121215" }
  bg-recessed: { light: "#f2f2f4", dark: "#0e0e11" }
  bg-control: { light: "rgba(9,9,11,0.06)", dark: "#1b1b1f" }
  border-hairline: { light: "rgba(9,9,11,0.08)", dark: "rgba(255,255,255,0.08)" }
  border-strong: { light: "rgba(9,9,11,0.15)", dark: "rgba(255,255,255,0.15)" }
  text-primary: { light: "#09090b", dark: "#fafafa" }
  text-secondary: { light: "#52525b", dark: "#a1a1aa" }
  text-faint: { light: "#63636e", dark: "#82828c" }
  action-primary: { light: "#09090b", dark: "#fafafa" }
  action-primary-ink: { light: "#fafafa", dark: "#09090b" }
  accent: { light: "#09090b", dark: "#fafafa" }
  ok: { light: "#15803d", dark: "#22c55e" }
  warn: { light: "#b45309", dark: "#f59e0b" }
  danger: { light: "#dc2626", dark: "#ef4444" }
typography:
  body: "'Geist', -apple-system, BlinkMacSystemFont, 'Segoe UI', system-ui, sans-serif"
  mono: "'Geist Mono', ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace"
  weights: [400, 500, 600]
  scale: "title 26/600, section 16/600, body 14/400, row title 14/500-600, meta 12/400-500"
spacing: [4, 8, 10, 12, 14, 16, 20, 24, 32]
radii:
  control: "8px"
  card: "12px"
  modal: "14px"
  chip: "6px"
icons: "inline Lucide-style SVG · 1.6px stroke · 14/16px · currentColor"
---

# Design System: Local inference

## North Star
A quiet instrument panel on an Open Canvas: monochrome precision chrome (Geist Sans + Geist Mono, zero decorative blue) and hairline-separated flat rows, with one rich moment — the live hardware diagram (card art, cells, fan, owner dots and wires) and the benchmark charts where color carries data.

## Chrome vs Moments
- **Chrome (95 %)**: Harness Design System v2.1 monochrome ramp (light canvas `#fcfcfc`, surface `#f1f1f2`; dark canvas `#09090b`, surface `#121215`, control `#1b1b1f`), hairline borders 8–15 % opacity, zero shadow on dark, primary action solid monochrome (`#09090b`/`#fafafa` in light, `#fafafa`/`#09090b` in dark), zero decorative blue on chrome or links.
- **Open Canvas**: flat service lists and folded accordions sit directly on `--bg` separated by 1 px hairlines; `--card` surface is reserved for the hardware diagram, benchmark charts, dialogs, popovers, and toast.
- **Moment signature**: the hardware diagram (board art, lit cells, fan, colored owner bubbles and wires) and benchmark bars; library category colors live only on a small dot on the category icon.

## Token Intent (when to use / never)
- `action-primary`: one solid neutral action per view or row (Start, Load, Save). Secondary and ghost actions stay quiet.
- `accent`: monochrome focus ring and picker selection dot (zero decorative blue). Links (`Open`, `API`) use muted ink transitioning to primary ink on hover.
- `ok` / `warn` / `danger`: real live state only (running, starting/failed, stopped error), as a dot, text or quiet chip. Never decorative.
- `mono` (`Geist Mono`, `tabular-nums`): counts, percentages, durations, timestamps, model ids, systemd units, commands, benchmark tables, logs. Never on prose labels or titles.
- `--w-*` / `--pcb` / `--s*`: diagram owners and equipment, chart series. Only inside the diagram or benchmark charts.

## Controls & Components
- Buttons: 32 px (44 touch), radius 8, weight 500. Row overflow menu is an ellipsis icon SVG in a square button (bottom sheet on phone).
- Pickers: one theme-matched popover (`.pick`) replaces every native select (theme choice, log container); keyboard Enter/Space/Arrow/Home/End/Escape, `role=combobox` + `role=listbox`.
- Rows: flat list items inside one surface panel separated by hairlines (no nested cards, no colored left stripes). Status is a dot plus text.
- Dividers: none around headers (dialog, benchmark tabs, row menu) or at the outer edges of a list; spacing is enough. Hairlines stay between rows.
- Page statuses (server unreachable, arbiter warnings, pinned model): inline dot or icon plus short text, never a filled box.
- Library: model tiles without borders; icon, name (wraps, never silently cut), one meta line; running ring + "Running" in ok color.

## References Measured (2026-12-28)
- `agentdesk` `DESIGN.md` and `index.html` tokens (same pass): identical neutral ramp, muted/faint calibration, picker component and 44 px touch rules.
- `openbot-hub/openbot` `packages/brand/src/tokens.css`: canvas `#141414` / `#1a1a1a`, borders `3.5–4.5 %`, `box-shadow: none`, action `#f0f0f0` / ink `#141414`.

## Non-negotiable Don'ts
- Zero raw color or font-family outside the token blocks (`:root`, `[data-theme="dark"]`, dark media block).
- Zero Unicode glyph or emoji as a UI icon; zero native `<select>` or visible file input.
- Zero uppercase + tracked eyebrows, zero weight 800/900, zero em-dash in UI copy, no "A · B · C" chains as design.
- Zero card-in-card, zero colored left stripe, zero shadow on dark cards.
- Text stays readable: muted and faint text calibrated to at least 4.5:1 on canvas and card, both themes; nothing below 12 px.
