---
name: local-inference
mode: operate
colors:
  bg-canvas: { light: "#f5f5f6", dark: "#141414" }
  bg-surface: { light: "#ffffff", dark: "#1a1a1a" }
  bg-recessed: { light: "#f1f1f3", dark: "#181818" }
  bg-control: { light: "rgba(20,20,20,0.06)", dark: "rgba(255,255,255,0.07)" }
  border-hairline: { light: "rgba(20,20,20,0.075)", dark: "rgba(255,255,255,0.065)" }
  border-strong: { light: "rgba(20,20,20,0.13)", dark: "rgba(255,255,255,0.11)" }
  text-primary: { light: "#1c1c1e", dark: "#f2f2f2" }
  text-secondary: { light: "#5f5f64", dark: "#a3a3a7" }
  text-faint: { light: "#6c6c71", dark: "#8c8c91" }
  action-primary: { light: "#1a1a1a", dark: "#f0f0f0" }
  action-primary-ink: { light: "#ffffff", dark: "#141414" }
  accent: { light: "#0071e3", dark: "#2f8fff" }
  ok: { light: "#187a42", dark: "#4cc38a" }
  warn: { light: "#b25e09", dark: "#e8a13d" }
  danger: { light: "#cc2f27", dark: "#ff6b63" }
typography:
  body: "-apple-system, BlinkMacSystemFont, 'SF Pro Text', Inter, 'Segoe UI', system-ui, sans-serif"
  mono: "ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace"
  weights: [400, 500, 600]
  scale: "title 26/600, section 16/600, body 14/400, row title 14/500-600, meta 12/400-500"
spacing: [4, 8, 10, 12, 14, 16, 20, 24, 32]
radii:
  control: "8px"
  card: "14px"
  modal: "16px"
  chip: "6px"
icons: "inline Lucide-style SVG · 1.6px stroke · 14/16px · currentColor"
---

# Design System: Local inference

## North Star
A quiet instrument panel: neutral chrome and flat rows, with one rich moment, the live hardware diagram (card art, cells, fan, owner dots and wires) and the benchmark charts where color carries data.

## Chrome vs Moments
- **Chrome (95 %)**: one neutral ramp per theme (light canvas `#f5f5f6`, surface `#ffffff`; dark canvas `#141414`, surface `#1a1a1a`), hairline borders 6.5–13 % opacity, zero shadow on dark, primary action solid neutral (light: black/white, dark: light/black).
- **Moment signature**: the hardware diagram (board art, lit cells, fan, colored owner bubbles and wires) and benchmark bars; library category colors live only on a small dot on the category icon.

## Token Intent (when to use / never)
- `action-primary`: one solid neutral action per view or row (Start, Load, Save). Secondary and ghost actions stay quiet.
- `accent`: links, focus ring, picker highlight, active tab underline. Never as a card wash.
- `ok` / `warn` / `danger`: real live state only (running, starting/failed, stopped error), as a dot, text or quiet chip. Never decorative.
- `mono`: model ids, systemd units, commands, logs. Never on labels or titles.
- `--w-*` / `--pcb` / `--s*`: diagram owners and equipment, chart series. Only inside the diagram or benchmark charts.

## Controls & Components
- Buttons: 32 px (44 touch), radius 8, weight 500. Row overflow menu is an ellipsis icon SVG in a square button (bottom sheet on phone).
- Pickers: one theme-matched popover (`.pick`) replaces every native select (theme choice, log container); keyboard Enter/Space/Arrow/Home/End/Escape, `role=combobox` + `role=listbox`.
- Rows: flat list items inside one surface panel separated by hairlines (no nested cards, no colored left stripes). Status is a dot plus text.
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
