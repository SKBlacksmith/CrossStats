# Changelog

Versions are `X.Y.Z`: a patch is a fix or cosmetic pass, a minor adds
functionality, a major removes or renames something you already depend on.

## 2.2.0

Everything that went into the widget after 2.1.0, reviewed as one package (the
interim 2.1.1/2.1.2 numbers were per-edit patches, never tagged; they are folded
in here).

- **`Peak core` row, finished.** The core's name comes BEFORE its strip
  (`Peak core: cpu 4 ⣀⣀⣀⣀ 8%`) and is right-justified to two places, so the row
  no longer shifts a character as the busy core crosses 9 → 10. The row carries
  the same braille history as `Cpu usage` (`cpu_core_max_history`, sampled at
  `display.history_interval`).
- **One aux column for the whole view.** Blocks still group rows by shape, but the
  aux column's right edge is shared: a block whose labels are shorter gets a wider
  aux column, keeping `label + aux` constant. Strips, GB pairs, the turbo word and
  the disk volumes therefore end on one vertical in every section, without
  widening the view.
- **`swap_usage` shows used / total GB** like `mem_usage` (`1.2G / 8G  15%`); zram
  counts as swap. GB values print without a trailing `.0`.
- **`load_avg` moved into `CPU & MEM`** (it was in `SYSTEM`; one row, not two).
  Shipped default only — an existing user config keeps its own item list.
- **`centermid` removed.** `disk_usage`'s used/total cell is right-aligned now, so
  no row asks for a centred middle cell; the layout variant, its plan fields and
  its docs went with it.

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
