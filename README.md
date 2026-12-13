# Cross Stats

System stats on your **KDE Plasma desktop**, in a rich, paginated widget — driven
by a lightweight Python daemon. A fork of [PiroStats](https://github.com/lucazade/pirostats)
by Luca Forina, with desktop-only enforcement, per-interface networking and WAN info.

<table>
  <tr>
    <td align="center" width="50%"><img src="screenshots/desktop-white-text.png" alt="Desktop mode, white text" width="50%"><br><em>Desktop mode — transparent, white text</em></td>
    <td align="center" width="50%"><img src="screenshots/desktop-black-text.png" alt="Desktop mode, black text" width="50%"><br><em>Desktop mode — transparent, black text</em></td>
  </tr>
  <tr>
    <td align="center" width="50%"><img src="screenshots/graphs.png" alt="Graphs page" width="50%"><br><em>Graphs page</em></td>
    <td align="center" width="50%"><img src="screenshots/process.png" alt="Top processes page" width="50%"><br><em>Top processes page</em></td>
  </tr>
</table>

Cross Stats renders CPU, memory, drives, GPU, temperatures, batteries, network and
load as HTML that a bundled Plasma applet displays. The daemon runs in memory and
atomically writes the widget's HTML to `$XDG_RUNTIME_DIR/pirostats`, and the applet
just cats it, so there are **zero process forks in the hot path**.

## Features

- **Desktop only** — the widget lives on the desktop, where it has the room for the
  full stats view. A panel placement is refused: KDE's metadata can't express that
  (libplasma lists every applet on a desktop session), so the applet itself says
  "Desktop only" and stops instead of rendering a cramped strip.
- **Sections** — the stats view grouped into titled sections (CPU & MEM, drives,
  GPU, thermal, batteries, I/O, system), each an ordered list of items in the
  config.
- **Deep-dive pages** — scroll the mouse wheel over the widget to page through it:
  top processes, per-core CPU, listening connections, fastfetch system info, and
  history graphs (CPU / memory / GPU / network area charts). Enable and order them
  in the config.
- **Look** — Plasma's background or transparent on the wallpaper, with the text
  and halo colors that stay legible over any image, and a width the daemon renders
  to. Set it in the widget's *Appearance* page.
- **Auto light/dark** — follows the Plasma color scheme, hot-reloaded.
- **Per-machine overrides** — sensor mappings and item tweaks auto-detected from
  the DMI board/product name, so one config works across all your machines.
- **Pinned network interfaces** — `[network].interfaces` shows one Up/Down pair
  per configured NIC while it exists (even with the link down), instead of only
  the default route.
- **External IP & geo** — optional `[wan_info]` section: a timer-driven
  `pirostats wan-update` refreshes a JSON file; the daemon only reads it, so the
  hot loop never touches the network.

## Requirements

- **KDE Plasma 6**
- **Python 3.11+** (standard library only)
- A **Nerd Font** for the glyphs (the applet defaults to *NotoSansM Nerd Font Mono*).
  Pick it in the widget's *Appearance* page.
- Optional, per page/sensor: ss (iproute2) for the connections page, fastfetch
  for system info; psutil, pynvml (NVIDIA), and UPower/UDisks2 (via GDBus) for
  the corresponding hardware. AMD GPUs need nothing extra — they are read
  straight from `amdgpu`'s sysfs.

## Install

```bash
git clone https://github.com/SKBlacksmith/CrossStats.git
cd CrossStats
./install.sh
```

install.sh installs system-wide: the code tree under /usr/lib/pirostats, the
pirostats CLI in /usr/bin, the applet and icon, and the systemd --user service.
Run it as yourself: the file steps use sudo, enabling and starting the service is
done for you. It also works as root (`sudo ./install.sh`): the service is then set
up for the user who ran sudo, or, with no graphical session to reach (ssh), the
commands to run are printed. Your settings live in ~/.config/pirostats and are
never touched — see [Configuration](#configuration).

`PREFIX=/usr/local ./install.sh` installs somewhere else (default `/usr`, the same
paths as the AUR package); `DESTDIR` stages the files in a folder without touching
the system. `/usr/share/pirostats/` keeps a copy of `uninstall.sh` and the commit
it was installed from.

Then add the widget: **right-click the desktop → Add Widgets → search "Cross Stats"**.

install.sh restarts plasmashell (a couple of seconds, the desktop reloads) so the widget shows up in the list and an upgraded applet is reloaded. Re-run it to upgrade.
Remove everything with uninstall.sh (or `/usr/share/pirostats/uninstall.sh`, which
needs no clone).

## Upgrading from 1.x

2.0 is desktop-only and the config sections were renamed. Your settings are kept,
but a config copied before 2.0 needs two edits:

- `[tooltip]` and its per-section tables are now `[view]`; `[bar_tooltip]`,
  `[spark_tooltip]` and `[braille_tooltip]` are now `[bar]`, `[spark]` and
  `[braille]`. The old names still load (the daemon warns on its log), so nothing
  goes blank, but rename them to keep the log quiet.
- `[panel]`, `[panel_horizontal]`, `[panel_vertical]` and `[column_panel]` no
  longer exist: the widget cannot live in a panel. If it is in one, remove it there
  and add it to the desktop — a panel placement now shows a "Desktop only" notice
  instead of a cramped strip.

## Configuration

The installed tree under **/usr/lib/pirostats/** holds read-only defaults; your
overrides go in **~/.config/pirostats/**. Copy a default across and edit it —
everything hot-reloads.

- **config.toml** — behavior and data only (thresholds, item order, hardware).
  The view is a set of typed sections (cpumem, thermal, drives, gpu, batteries,
  io, system) with an order and per-section items. A config.toml in
  ~/.config/pirostats replaces the shipped one; run **pirostats list-items** for
  the valid metric:form names and the forms each metric supports. A typo'd name
  is dropped with a warning on the daemon's log.
- **Machines** — got more than one PC? The shipped machines.toml is just a how-to;
  list your machines in ~/.config/pirostats/machines.toml, each with a detection
  rule and its tweaks. The one matching the current host is merged on top of the
  config — one synced config works everywhere.
- **Style** — the shipped style/style-dark.css and style-light.css hold colors and
  spacing; drop a same-named file in ~/.config/pirostats/style/ to override it.
  config.toml never carries colors. Glyphs live in style/icons.toml, labels in
  lang/en.toml.

Everything hot-reloads: editing the TOML/CSS or switching the Global Theme
re-adapts the daemon on the next poll — no restart needed.

## CLI

```bash
pirostats render                    # render to text in the terminal (no daemon)
pirostats render --page processes   # render one view deep-dive page (processes|cpu_cores|connections|fastfetch|graphs)
pirostats probe                     # hardware discovery + raw readings
pirostats list-items                # valid metric:form tokens
pirostats profiling                 # per-item timing and cache state
systemctl --user status pirostats   # the live daemon
```

## How it works

The daemon's pipeline (in src/: sensors → formatter → render_model → mono_render)
renders the stats as monospace-aligned HTML; the applet in plasmoid/ displays it
and publishes its own width and glyph advance back to the daemon, which sizes the
view (and the graphs page) to them. See [docs/](docs/) for the design (DESIGN.md), layout
(LAYOUT.md), item catalogue (ITEMS.md) and performance (PERFORMANCE.md) notes.

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for what changed in each release and how to upgrade.

## License & credits

GPL-2.0-or-later — see [LICENSE](LICENSE).

The Plasma applet under [plasmoid/](plasmoid/) builds on **Command Output** by
Chris Holland (Zren) — <https://github.com/Zren/plasma-applet-commandoutput> —
also GPL-2.0-or-later. See [NOTICE](NOTICE).
