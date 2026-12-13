# Changelog

Versions are `X.Y.Z`: a patch is a fix or cosmetic pass, a minor adds
functionality, a major removes or renames something you already depend on.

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
