# Changelog

Versions are `X.Y.Z`: a patch is a fix or cosmetic pass, a minor adds
functionality, a major removes or renames something you already depend on.

## 2.1.2

- **`Peak core` reads "cpu4 ⣀⣀" — the core's name before its strip**, not after:
  the id first is the order the eye expects, and the strip stays the row's
  rightmost content.
- **Both strips line up.** `braille()` and `peak_core_aux()` right-align their
  cell, so the strip ends at the shared aux column's right edge in every row: the
  `Cpu usage` strip and the `Peak core` strip start and end at the same x, with
  the core's name occupying the padding to their left.

## 2.1.1

- **Peak core row aligned, and it now carries the history strip.** The core id
  used `pad_right`, and the rich-text engine drops a trailing `&nbsp;` at the end
  of the aux span: the row rendered one column short and its percentage sat a
  character left of the section's value column (measured on the desktop: 18 px
  off). It is `pad_left` now, like `mem_space`, which also restores the missing
  space after `Peak core:`.
- **`Peak core` gets the braille history** (`cpu_core_max_history`, sampled at
  `display.history_interval`, same buffer sizing as `cpu_history`) so the row
  reads like `Cpu usage`: a strip that stays low and jumps when a core pins.
  The canonical width reserves the full strip, so the widget does not grow while
  the buffer fills.
- **`swap_usage` shows used / total GB**, like `mem_usage` (`Swap usage: 1.2G / 8G
  15%`); zram counts as swap. GB values print without a trailing `.0`.

## 2.1.0

- **New item `cpu_core_max`** — the busiest core, next to the averaged `cpu_usage`.
  `cpu_usage` is a machine-wide `/proc/stat` average, so a single pinned thread
  (snapper's hourly cleanup, a backup, an indexer) reads as ~8% on a 12-thread
  machine while the package goes to 95 °C — measured on Firebat with
  `taskset -c 0 yes`: widget 8-11%, core 0 at 100%, 60 → 92 °C in 7 seconds.
  The row names the core and colors the number per core (`[thresholds].cpu_core_max`,
  default `[70, 90]`). Shipped `[view.cpumem]` enables it; delete the entry to
  drop the row. No config migration needed — an existing `items` list simply
  doesn't have it.
- The per-core read now also happens when only this item is enabled (before it
  was gated on the `cpu_cores` page).

## 2.0.1

- An SSID, an interface name or a process name containing `&` or `<` is escaped
  before it reaches the widget's HTML: such a name used to be read as markup and
  ate the rest of its row.
- A typo in `[view].order` (a section name with no matching table) now says so on
  the daemon's log instead of quietly rendering an empty view.

## 2.0.0

**The widget is desktop-only, and the panel is gone.**

The panel half of the code was dead weight once the placement itself was refused:
a second surface, its own section lists, an orientation detection reading Plasma's
applet config, an auto-fit that sized bars to the panel's width, and a whole second
render path. All of it is removed, on both sides.

- **Desktop only.** A panel placement shows a "Desktop only" notice and the widget
  stops; Plasma's metadata cannot express the restriction, so the applet enforces it.
- **Config sections renamed**: `[tooltip]` → `[view]`, `[bar_tooltip]` → `[bar]`,
  `[spark_tooltip]` → `[spark]`, `[braille_tooltip]` → `[braille]`. The old names
  still load with a warning, so an existing config keeps working.
- **Removed**: `[panel]`, `[panel_horizontal]`, `[panel_vertical]`, `[column_panel]`,
  `[bar_panel]`, `[spark_panel]`, `[braille_panel]`, the panel-only `glyphs` option,
  and the `:column` form.
- **Removed from the widget**: the compact panel representation, the hover tooltip,
  the pinned popup (middle-click), and the panel-only Appearance settings (sizes,
  alignment, fixed size, panel line height). The remaining font settings are keyed
  `fontSize`/`lineHeight` now, so a customized size or line height falls back to the
  default once — set it again in *Appearance*.
- **Daemon**: publishes `view.html` only; `--component`/`--layout` are gone from the
  `render` CLI.
- **Added**: a `Swap usage` row, directly under `Mem usage`.
- Docs, screenshots and the golden render are updated to the single view.

**Upgrading:** move the widget from the panel to the desktop, and rename the config
sections (see the README's *Upgrading from 1.x*).

## 1.1.0

- Glyphs for the System section rows.
- WAN geo string matches the reported IP's location.

## 1.0.0

First fork release: desktop widget geometry that follows the widget, interface-specific
networking, WAN info, desktop fit mode.
