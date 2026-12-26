"""
Configuration loading. Assets live under two roots: the shipped tree (CODE_ROOT
— the repo in dev, /usr/lib/pirostats when packaged) carries the read-only
defaults (config/, style/, lang/); the user's writable XDG dir
(~/.config/pirostats/) carries optional overrides. See default_config_path /
resolve_style / _load_machines for the per-asset resolution.
Supports optional per-machine overrides (machines.toml) auto-detected via the DMI
board/product name.
"""
from __future__ import annotations

import math
import os
import sys
import tomllib
from dataclasses import dataclass, field, fields
from pathlib import Path

from runtime import DESKTOP_GEOM_FILE


# ── Asset roots ───────────────────────────────────────────────────────────────
# The shipped tree: src/, config/, style/ and lang/ all sit under it, resolved
# relative to this file so the clone/package can live anywhere (dev under
# /mnt/..., a package under /usr/lib/pirostats).
CODE_ROOT = Path(__file__).resolve().parent.parent
# The user's writable override dir. A packaged install ships read-only defaults
# under CODE_ROOT; the user drops config.toml / machines.toml / style/ here to
# customize without touching /usr (the conky model — see the PKGBUILD notes).
XDG_DIR = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config")) / "pirostats"
SHIPPED_CONFIG   = CODE_ROOT / "config" / "config.toml"
SHIPPED_MACHINES = CODE_ROOT / "config" / "machines.toml"


def default_config_path() -> Path:
    """The config.toml loaded when the CLI gives no --config: the user's XDG copy
    (~/.config/pirostats/config.toml) if present, else the shipped default. The
    XDG file replaces the shipped one wholesale (conky model) — the user copies
    the default and edits it, rather than layering on top."""
    xdg = XDG_DIR / "config.toml"
    return xdg if xdg.exists() else SHIPPED_CONFIG


def resolve_style(name: str) -> Path:
    """Path to a style/ asset (a CSS file or icons.toml): the user's XDG override
    (~/.config/pirostats/style/<name>) if present, else the shipped one under
    CODE_ROOT. Resolved independently of the config path so it stays correct when
    config.toml itself is loaded from XDG."""
    xdg = XDG_DIR / "style" / name
    return xdg if xdg.exists() else CODE_ROOT / "style" / name


def user_machines_path() -> Path:
    """The user's own machines (~/.config/pirostats/machines.toml), merged on top of
    the shipped base. Absent on a fresh install; nothing personal ships."""
    return XDG_DIR / "machines.toml"


# ── Helpers ───────────────────────────────────────────────────────────────────

def _deep_merge(base: dict, override: dict) -> dict:
    result = base.copy()
    for k, v in override.items():
        if k in result and isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = _deep_merge(result[k], v)
        else:
            result[k] = v
    return result


def _from_dict(cls, data: dict):
    """Instantiate a dataclass from a dict, ignoring unknown keys."""
    known = {f.name for f in fields(cls)}
    return cls(**{k: v for k, v in data.items() if k in known})


# ── Config dataclasses ────────────────────────────────────────────────────────

# Built-in lower bound for the view width (monospace columns): keeps the
# view from looking cramped on a sparse config, before the main page's
# canonical width (usually larger) takes over. Not a user knob — a sensible
# minimum. See DisplayConfig.view_width / config.apply_canonical_width.
VIEW_WIDTH_FLOOR = 30

# Upper bound for the desktop fit, in monospace columns: a stretched widget on a
# wide screen must not turn every row into a ruler with the value glued to the far
# edge. 200 columns ≈ 1600 px at an 8 px font.
DESKTOP_WIDTH_MAX = 200


@dataclass
class DisplayConfig:
    poll_interval: float = 1.5
    history_interval: float = 1.5       # cadence at which the shared history buffer takes one sample, independent of poll_interval. Read by every consumer of that buffer: the spark and braille forms, and the graphs page (so a spark's time window = its length × this).
    language: str = "en"                # label language: loads lang/<language>.toml (i18n); see Config.labels
    top_process_name_max_len: int = 20  # compact top_process item (Top 1/2/3) only: truncate its comm names past this (0 = off). Its names are /proc/stat comm, kernel-capped at 15, so this only bites below 15; the processes PAGE names from cmdline and sizes its own elastic column. Not in config.toml.
    view_width: int = VIEW_WIDTH_FLOOR  # the RESOLVED widget width every page + the graphs PNG render to = max(VIEW_WIDTH_FLOOR, main-page canonical). Set at runtime by apply_canonical_width ← PanelFormatter.canonical_width (the widest content on this machine), so the pages all size to the main view and none resizes as content fluctuates. The default is the bare floor, used until it's computed. Not from config.toml.
    overlay: bool = False               # inspection overlay: style-overlay.css's per-cell diagnostic backgrounds on the live widget. Toggle here (hot-reloaded), watch it on the widget. Off in production.


@dataclass
class PagesConfig:
    """The view's deep-dive pages: which ones the mouse wheel cycles through,
    and the knobs of the only page that has any (graphs). The full stats view is
    always page 0 and is never listed in `order`."""
    # Deep-dive pages in wheel order; this lists what follows page 0. Remove/reorder
    # freely; an empty list means no pager at all (just the full view). Unknown ids
    # are ignored.
    order: list[str] = field(default_factory=lambda: ["processes", "cpu_cores", "connections", "fastfetch"])
    graph_history_length: int = 60      # samples the graphs page's history charts keep; only extends the shared cpu/mem history buffer when "graphs" is enabled (see sensors._read_cpu_usage/_read_mem_usage)
    graph_width: int = 315              # graphs page PNG width in px. AUTO-derived (= display.view_width cols × the view glyph advance the plasmoid publishes) so the charts match the main page's width at any view font size; this default is the fallback until a geom with the view advance arrives. Not set in config.toml.


@dataclass
class BarConfig:
    """Visual-only knobs for the cpu_usage:bar/mem_usage:bar bar — whether it
    renders at all is decided by the item in [view], not by anything here
    (see traces.bar_row).

    height is the bar glyphs' font-size in px (Qt RichText ignores CSS height,
    so the visual height of '█'/empty is its font-size); 0 = inherit the
    view default, no inline style emitted.

    Only the bar's size lives here: its glyphs are the form itself, fixed as
    traces.BAR_FILL_CHAR/BAR_EMPTY_CHAR, and its colour is CSS."""
    width: int = 22
    height: int = 0


@dataclass
class SparkConfig:
    """Visual-only knobs for the block spark (cpu_usage:spark/mem_usage:spark) —
    length in chars; the color comes from the cpu_spark/mem_spark
    thresholds. Enable/disable lives in the item toggle, not here. The sampling
    cadence of the shared history buffer is display.history_interval."""
    cpu_spark_length: int = 5
    mem_spark_length: int = 5


@dataclass
class BrailleConfig:
    """Visual-only knobs for the braille spark (cpu_usage:braille/mem_usage:braille) —
    length in chars (2 samples/char internally). Colored by the grad-* gradient,
    no threshold. Independent from SparkConfig so the two can have different
    widths; both read the same history buffer (display.history_interval)."""
    cpu_braille_length: int = 5
    mem_braille_length: int = 5


# cpu_usage:braille/mem_usage:braille pack 2 samples/char (see traces.braille_html)
# — to occupy the same visual width as the 1-sample/char block spark at the
# same *_history_length, they need 2x the underlying samples. sensors.py sizes
# its history deque off this so the buffer is never the bottleneck, regardless
# of whether braille items are actually enabled (the extra ints cost nothing).
BRAILLE_LENGTH_MULTIPLIER = 2


# ── Sections (view structure) ──────────────────────────────────────────────
# The view is an ordered list of typed Sections; each Section has a title and
# an ordered list of item names (membership = the item is enabled; list order =
# render order). Whether an item actually shows is membership AND its hardware
# gate (see formatter._available): a section with no visible item collapses
# entirely, title and separator included.

@dataclass
class Section:
    key: str
    title: str = ""
    items: list[str] = field(default_factory=list)


@dataclass
class ViewLayout:
    sections: list[Section] = field(default_factory=list)

    def has(self, name: str) -> bool:
        """True if `name` is a member of any section (i.e. enabled by config,
        before the hardware gate)."""
        return any(name in s.items for s in self.sections)

    def item_set(self) -> set[str]:
        return {it for s in self.sections for it in s.items}


@dataclass
class ThresholdConfig:
    """3-band color thresholds: [mid, high]. Below 'mid' -> low color, between mid and high -> mid, from high -> high."""
    cpu_usage: list[int] = field(default_factory=lambda: [70, 90])
    # Busiest single core: a machine-wide average hides one pinned thread, so
    # this one is judged per core (100% of one core = red, not 8%).
    cpu_core_max: list[int] = field(default_factory=lambda: [70, 90])
    # Sparks sit lower than their value twins on purpose: the block height already
    # carries the level, so the colour is free to mark activity below the point
    # where the number itself deserves attention.
    cpu_spark: list[int] = field(default_factory=lambda: [55, 80])
    mem_spark: list[int] = field(default_factory=lambda: [50, 75])
    mem_usage: list[int] = field(default_factory=lambda: [60, 80])
    # Top-processes page: per-process bands, distinct from the system-wide ones
    # above — a single process rarely reaches 60% RAM, so those would never fire.
    top_process_cpu: list[int] = field(default_factory=lambda: [70, 90])
    top_process_mem: list[int] = field(default_factory=lambda: [25, 50])
    swap_usage: list[int] = field(default_factory=lambda: [50, 70])
    # The temperature and disk bands end where NotifyThresholds fires, so the crit
    # colour and the desktop alert mean the same thing. A usage band's mid, though,
    # depends on what the percentage counts: a rate is healthy at full scale (a
    # pinned CPU is working, nothing runs out) so it sits high, while occupancy of
    # something finite fails there (OOM, VRAM spill, ENOSPC) and the colour tracks
    # the headroom, so it starts lower. disk_usage is the earliest of the occupancy
    # three: the only slow, monotone one, its yellow means "trajectory", not "now".
    disk_usage: list[int] = field(default_factory=lambda: [60, 80])
    cpu_temp: list[int] = field(default_factory=lambda: [70, 80])
    gpu_nvidia_temp: list[int] = field(default_factory=lambda: [70, 80])
    gpu_nvidia_usage: list[int] = field(default_factory=lambda: [70, 90])
    gpu_nvidia_mem_usage: list[int] = field(default_factory=lambda: [60, 80])
    gpu_intel_usage: list[int] = field(default_factory=lambda: [70, 90])
    # Same bands as Nvidia: these read amdgpu's `edge` sensor, whose range tracks
    # the Nvidia figure closely (the hotter junction/mem sensors would not).
    gpu_amd_usage: list[int] = field(default_factory=lambda: [70, 90])
    gpu_amd_mem_usage: list[int] = field(default_factory=lambda: [60, 80])
    gpu_amd_temp: list[int] = field(default_factory=lambda: [70, 80])
    hd_temp: list[int] = field(default_factory=lambda: [55, 60])
    # Batteries: inverted logic (low charge = alarm): [red, green]. A charge only
    # falls, so a green cutoff at 80 left four fifths of the range amber; the red
    # cutoff is NotifyThresholds' own, making amber "find the charger" and red the
    # alert. battery_sys goes lower on both: a laptop at 20% still has time, a
    # peripheral reports in coarse steps and dies without warning.
    battery_sys: list[int] = field(default_factory=lambda: [10, 30])
    battery_mouse: list[int] = field(default_factory=lambda: [20, 40])
    battery_kbd: list[int] = field(default_factory=lambda: [20, 40])
    # Wifi signal: same inverted logic as batteries (low % = weak signal = alarm).
    wifi_signal: list[int] = field(default_factory=lambda: [30, 60])
    # Per-antenna signal, in dBm (both antennas share it): same inverted logic.
    wifi_ant: list[int] = field(default_factory=lambda: [-70, -60])
    # Single-value binary threshold: v > threshold -> green (active), otherwise no color.
    gpu_nvidia_dec_usage: int = 1
    gpu_intel_dec_usage: int = 1
    # Load avg: thresholds as a fraction of cores (v / nproc), not an absolute value ->
    # [mid, high] stays correct regardless of how many cores the machine has. The longer
    # the window, the lower the thresholds: sustained load is worse than a brief spike.
    load_avg_1: list[float] = field(default_factory=lambda: [1.0, 1.5])
    load_avg_5: list[float] = field(default_factory=lambda: [0.9, 1.3])
    load_avg_15: list[float] = field(default_factory=lambda: [0.8, 1.1])


@dataclass
class NotifyThresholds:
    """Thresholds that trigger a desktop notification (independent of color thresholds)."""
    disk_usage: int = 80
    cpu_temp: int = 80
    gpu_nvidia_temp: int = 80
    gpu_amd_temp: int = 80
    hd_temp: int = 60
    battery_sys: int = 10
    battery_mouse: int = 20
    battery_kbd: int = 20
    # Debounce shared by cpu_temp/gpu_nvidia_temp/gpu_amd_temp/hd_temp (notifier._sustained):
    # seconds a reading must hold over its threshold to notify, and degrees it
    # must then fall below it to re-arm. Boost bursts cross the trip point for a
    # fraction of a second, so without these an idle machine alerts on noise.
    temp_sustain_seconds: int = 60
    temp_hysteresis: int = 5
    # Load avg 15min: fraction of cores (v / nproc) and minimum duration above
    # threshold. Kept equal to ThresholdConfig.load_avg_15's crit end, so the alert
    # doesn't fire while the row is still amber.
    load_avg_15: float = 1.1
    load_avg_minutes: int = 10


@dataclass
class NotificationConfig:
    disk_usage: bool = True
    disk_smart: bool = True
    # OFF by default: under normal heavy load (gaming, compiling) these fire
    # correctly but constantly and read as noise — see config.toml [notifications].
    cpu_temp: bool = False
    gpu_nvidia_temp: bool = False
    gpu_amd_temp: bool = False
    load_avg: bool = False
    hd_temp: bool = True
    battery_sys: bool = True
    battery_mouse: bool = True
    battery_kbd: bool = True
    server_check: bool = False


@dataclass
class SensorOverrides:
    """Manual hwmon sensor spec in 'chip|file' format (same as bash conf)."""
    cpu_temp: str | None = None
    fan1_speed: str | None = None
    fan2_speed: str | None = None
    fan3_speed: str | None = None
    fan4_speed: str | None = None
    hd1_temp: str | None = None
    hd2_temp: str | None = None
    hd3_temp: str | None = None
    hd4_temp: str | None = None


@dataclass
class DiskConfig:
    # "auto" discovers the real current mounts under auto_roots (plus "/" always)
    # via psutil.disk_partitions(), so external drives appear/disappear on their
    # own. Or an explicit list of mountpoints for manual control (e.g. ["/", "/mnt/data"]).
    mounts: list[str] | str = "auto"
    auto_roots: list[str] = field(default_factory=lambda: ["/mnt", "/media", "/run/media"])
    smart: bool = True
    # SMART self-assessment changes on the order of days, not seconds, so it's
    # checked on a long TTL rather than every poll. The SmartUpdate call is cheap
    # on SSD/NVMe (~15-50ms) but slow on spinning HDDs — the ATA command can cost
    # ~0.5s and *wakes the disk* from power-saving — so rotational drives get a
    # much longer TTL (selected per-disk in collect() via the kernel's rotational
    # flag, not by ata/nvme: a SATA SSD is 'ata' but not rotational).
    smart_interval: float = 3600.0       # SSD/NVMe (non-rotational): 1h
    smart_interval_hdd: float = 21600.0  # spinning HDD (rotational): 6h


@dataclass
class BatteryConfig:
    mouse_unifying: str | None = None
    kbd_unifying: str | None = None
    mouse_bolt: int | None = None
    kbd_bolt: int | None = None
    mouse_name: str | None = None
    kbd_name: str | None = None


@dataclass
class SystemUpdatesConfig:
    # Path written by an external updates checker (e.g. a systemd --user timer
    # running `checkupdates | wc -l > FILE`). The daemon only reads this file —
    # no subprocess, no shell — so the poll loop never blocks. Empty = disabled.
    file: str = ""


@dataclass
class ServerCheckConfig:
    # Path written by an external ping checker ("1" = reachable, "0" = not).
    # The daemon only reads this file — no in-loop ping subprocess that would
    # stall the poll for the ping's round-trip. Empty = disabled.
    file: str = ""


@dataclass
class NetworkConfig:
    # Explicit interfaces whose presence under /sys/class/net is monitored.
    # Empty preserves the legacy default-route interface behavior.
    interfaces: list[str] = field(default_factory=list)


@dataclass
class WanInfoConfig:
    # Path to a JSON file maintained by an external updater (e.g. a systemd
    # --user timer): {"ip", "city", "country", "isp", "updated"}. The daemon
    # only reads the file — no network I/O in the poll loop. Empty = disabled.
    file: str = ""
    max_age: int = 900   # seconds; older data renders as empty


@dataclass
class Config:
    display: DisplayConfig = field(default_factory=DisplayConfig)
    bar: BarConfig = field(default_factory=BarConfig)
    spark: SparkConfig = field(default_factory=SparkConfig)
    braille: BrailleConfig = field(default_factory=BrailleConfig)
    view: ViewLayout = field(default_factory=ViewLayout)
    pages: PagesConfig = field(default_factory=PagesConfig)
    thresholds: ThresholdConfig = field(default_factory=ThresholdConfig)
    notify_thresholds: NotifyThresholds = field(default_factory=NotifyThresholds)
    notifications: NotificationConfig = field(default_factory=NotificationConfig)
    # Glyphs (theme, style/icons.toml) and labels (i18n, lang/<language>.toml):
    # flat metric→string tables, loaded from external files like style-dark.css —
    # NOT part of the config, no override. labels["delimiter"] separates label
    # and value in the view; labels["history"] is the history side of combos.
    icons: dict = field(default_factory=dict)
    labels: dict = field(default_factory=dict)
    sensors: SensorOverrides = field(default_factory=SensorOverrides)
    disks: DiskConfig = field(default_factory=DiskConfig)
    battery: BatteryConfig = field(default_factory=BatteryConfig)
    system_updates: SystemUpdatesConfig = field(default_factory=SystemUpdatesConfig)
    server_check: ServerCheckConfig = field(default_factory=ServerCheckConfig)
    network: NetworkConfig = field(default_factory=NetworkConfig)
    wan_info: WanInfoConfig = field(default_factory=WanInfoConfig)
    machine: str = ""   # name of the matched machine block (machines.toml), "" if none matched


# ── Machine detection ─────────────────────────────────────────────────────────

def detect_machine(machines: dict) -> str | None:
    """The name of the first machine block whose [<name>.detect] matches this host's
    DMI board/product name, or None when none match (only config.toml applies)."""
    try:
        board   = Path("/sys/class/dmi/id/board_name").read_text().strip()
        product = Path("/sys/class/dmi/id/product_name").read_text().strip()
    except OSError:
        return None

    for name, mdata in machines.items():
        if not isinstance(mdata, dict):
            continue
        d = mdata.get("detect", {})
        if not d:
            continue
        if d.get("board_contains", "") and d["board_contains"] in board:
            return name
        if d.get("board_startswith", "") and board.startswith(d["board_startswith"]):
            return name
        if d.get("product_contains", "") and d["product_contains"] in product:
            return name
    return None


# ── TOML loading ──────────────────────────────────────────────────────────────

def _build_section(cls, raw: dict, key: str):
    return _from_dict(cls, raw.get(key, {}))


def _load_toml_at(path: Path) -> dict:
    """Load a flat TOML table (metric→string) from an absolute path, or {} if it's
    missing/unreadable. Used for the glyphs (style/icons.toml, theme) and labels
    (lang/<language>.toml, i18n) — external files like style-dark.css, resolved
    against the asset roots (see resolve_style / CODE_ROOT), not the config."""
    if not path.exists():
        return {}
    try:
        with path.open("rb") as f:
            return tomllib.load(f)
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def _resolve_items(sec: dict) -> list[str]:
    """Final ordered item list for one section: base `items`, then `items_add`
    (appended if absent) and `items_remove` applied — the additive/subtractive
    override knobs a machine block uses to extend a section without restating it.
    `items` itself, when set by a machine block, has already replaced the base list
    via _deep_merge before we get here."""
    items = list(sec.get("items", []))
    for add in sec.get("items_add", []):
        if add not in items:
            items.append(add)
    for rm in sec.get("items_remove", []):
        if rm in items:
            items.remove(rm)
    return items


def _parse_view_layout(raw_layout: dict) -> ViewLayout:
    """Build a ViewLayout from a [view] table: `order` (+ a machine's
    `order_add`) lists section keys in render order; each key maps to a section
    sub-table with `title` and `items`."""
    order = list(raw_layout.get("order", []))
    for k in raw_layout.get("order_add", []):
        if k not in order:
            order.append(k)
    sections: list[Section] = []
    for key in order:
        sec = raw_layout.get(key)
        if not isinstance(sec, dict):
            # `order` names a section that has no table: a typo here renders an
            # empty view, which looks like a broken widget. Say it out loud.
            print(f"pirostats: [view].order names '{key}', but there is no "
                  f"[view.{key}] table — skipping it", file=sys.stderr)
            continue
        sections.append(Section(key=key, title=sec.get("title", ""), items=_resolve_items(sec)))
    if not sections and order:
        print("pirostats: [view] parsed to no sections — check its `order` keys",
              file=sys.stderr)
    return ViewLayout(sections=sections)


# ── Desktop geometry: the widget's real width + glyph advance ────────────────
# The widget publishes what only it knows live: the usable width of its text
# area in px and the on-screen advance of one monospace glyph (TextMetrics, so
# it reflects the font size and DPI). The daemon turns them into the render
# width (fit mode) and the graphs PNG width, instead of guessing either.

@dataclass
class DesktopGeometry:
    """Facts the desktop widget publishes in DESKTOP_GEOM_FILE: the text area's
    usable width, the real glyph advance of its OWN drawing font (px), and
    whether fit mode ([display].desktop_fit) holds that width. Absent/unusable
    file = None: the widget is not up yet."""

    usable_px: float
    glyph_adv: float
    fit: bool


def _read_desktop_geom() -> DesktopGeometry | None:
    """The desktop widget's geometry, or None when the file is absent or unusable
    (a half-written, degenerate or non-finite line). There is deliberately no
    persisted copy: the file exists only while a desktop widget does — a stale
    one must never keep driving the render after the widget is gone."""
    try:
        parts = DESKTOP_GEOM_FILE.read_text().split()
    except OSError:
        return None
    if len(parts) < 3:
        return None
    try:
        usable, adv, fit = float(parts[0]), float(parts[1]), int(parts[2])
    except ValueError:
        return None
    if not (math.isfinite(usable) and math.isfinite(adv)) or usable <= 0 or adv <= 0:
        return None
    return DesktopGeometry(usable_px=usable, glyph_adv=adv, fit=fit == 1)


def _apply_desktop_width(cfg: "Config", desk: DesktopGeometry | None) -> None:
    """Render the desktop widget to the width it actually has (fit mode).

    Upstream sizes a desktop widget TO its content (itemWidth = contentWidth) and
    sizes the content from the canonical (content-derived) width, so dragging the
    widget bigger only grows the frame: the monospace grid inside keeps its baked
    column count. A widget in fit mode instead keeps the width it is given and
    publishes fit=1 in DESKTOP_GEOM_FILE; that width then becomes the render
    width, in whole columns (`usable / glyph advance`, floored so the value
    column never wraps). A no-op when there is no desktop geometry or fit is
    off — a desktop widget in upstream mode keeps the canonical width.

    Called from apply_canonical_width so every caller gets it, and AFTER the
    canonical is written: in fit mode it replaces that value on the desktop only."""
    if desk is None or not desk.fit:
        return
    cols = int(desk.usable_px / desk.glyph_adv)
    if cols <= 0:
        return
    cfg.display.view_width = max(VIEW_WIDTH_FLOOR, min(cols, DESKTOP_WIDTH_MAX))


def apply_canonical_width(cfg: "Config", canonical: int) -> None:
    """Resolve the view width the pages render to = max(VIEW_WIDTH_FLOOR,
    canonical), then re-derive the graphs PNG width from it. `canonical` comes from
    PanelFormatter.canonical_width (which needs a formatter + readings, so this
    can't run inside load_config); the daemon/render call it once cfg, hw and a
    readings snapshot exist. 0 = skip (nothing to measure), leaving the default.

    view_width is written fresh from the FLOOR each call (not read back), so a
    shrinking canonical — a disk unmounted, the interface shortened — lowers the
    width again instead of the field ratcheting up against its own previous max."""
    d = cfg.display
    if canonical > 0:
        d.view_width = max(VIEW_WIDTH_FLOOR, canonical)
    desk = _read_desktop_geom()
    # Only in fit mode: replaces the canonical with the width the widget really
    # has. No-op for a desktop widget without fit.
    _apply_desktop_width(cfg, desk)
    # The graphs PNG is sized from the desktop widget's OWN glyph advance when one
    # is published: a desktop widget never shrinks back, so a graphs page wider
    # than its text would stretch it for good.
    adv = desk.glyph_adv if desk is not None else None
    if adv:
        cfg.pages.graph_width = round(d.view_width * adv)


def machines_path_for(config_path: Path) -> Path:
    """machines.toml next to a given config.toml (an explicit --config keeps its
    own machines sibling, so a self-contained config set — and the tests — stay
    isolated from the user's real hardware)."""
    return config_path.parent / "machines.toml"


def machine_source_paths(config_path: Path | None) -> list[Path]:
    """The machines.toml files that feed load_config(config_path), in load order
    — what the daemon watches for hot-reload. Mirrors _load_machines' choice: the
    default resolution reads the shipped base + the user's XDG override; an
    explicit --config reads only its own sibling."""
    if config_path is None:
        return [SHIPPED_MACHINES, user_machines_path()]
    return [machines_path_for(config_path)]


def _load_machines(config_path: Path | None) -> dict:
    """Machine blocks (one top-level table per machine) merged low→high priority
    from machine_source_paths(config_path) — the shipped base + the user's XDG
    override for the default resolution, or just the sibling of an explicit
    --config. {} if none exist."""
    machines: dict = {}
    for p in machine_source_paths(config_path):
        if not p.exists():
            continue
        try:
            with p.open("rb") as f:
                machines = _deep_merge(machines, tomllib.load(f))
        except (OSError, tomllib.TOMLDecodeError):
            pass
    return machines


# 2.0 renamed the view's sections and the form blocks: [tooltip] -> [view] and
# [bar_tooltip]/[spark_tooltip]/[braille_tooltip] -> [bar]/[spark]/[braille].
# A config copied before that would otherwise parse to an EMPTY view, so the old
# names are still read (with a warning) instead of silently rendering nothing.
_LEGACY_SECTIONS = {
    "tooltip": "view",
    "bar_tooltip": "bar",
    "spark_tooltip": "spark",
    "braille_tooltip": "braille",
}


def _accept_legacy_sections(raw: dict) -> dict:
    """Map the pre-2.0 section names onto their current ones, warning once."""
    for old, new in _LEGACY_SECTIONS.items():
        if old not in raw:
            continue
        if new in raw:
            raw.pop(old)          # the current name wins; the old one is dead weight
        else:
            raw[new] = raw.pop(old)
            print(f"pirostats: config section [{old}] is now [{new}] — please rename it",
                  file=sys.stderr)
    return raw


def load_config(path: Path | None = None) -> Config:
    """Load config.toml (+ the matching machines.toml block) into a Config."""
    # Machine files feed off the ORIGINAL path arg: None → the default resolution
    # (shipped base + the user's XDG machines); an explicit --config → only its own
    # sibling, keeping it (and the tests) self-contained. The machine whose
    # [<name>.detect] matches this host merges over the config below — no selector,
    # the hardware picks it.
    machines = _load_machines(path)
    if path is None:
        path = default_config_path()
    if not path.exists():
        return Config(machine=detect_machine(machines) or "")

    with path.open("rb") as f:
        raw = tomllib.load(f)

    machine = detect_machine(machines)
    if machine:
        raw = _deep_merge(raw, machines[machine])
    raw = _accept_legacy_sections(raw)

    # Glyphs and labels are external files like style-dark.css, resolved against
    # the asset roots (not the config path): style/icons.toml (theme, XDG-
    # overridable) and lang/<language>.toml (i18n, shipped).
    language  = raw.get("display", {}).get("language", "en")
    icons  = _load_toml_at(resolve_style("icons.toml"))
    labels = _load_toml_at(CODE_ROOT / "lang" / f"{language}.toml")

    cfg = Config(
        display        = _build_section(DisplayConfig,        raw, "display"),
        bar    = _build_section(BarConfig,            raw, "bar"),
        spark  = _build_section(SparkConfig,          raw, "spark"),
        braille = _build_section(BrailleConfig,       raw, "braille"),
        view        = _parse_view_layout(raw.get("view", {})),
        pages          = _build_section(PagesConfig,          raw, "pages"),
        thresholds     = _build_section(ThresholdConfig,      raw, "thresholds"),
        notify_thresholds = _build_section(NotifyThresholds,  raw, "notify_thresholds"),
        notifications  = _build_section(NotificationConfig,   raw, "notifications"),
        icons          = icons,
        labels         = labels,
        sensors        = _build_section(SensorOverrides,      raw, "sensors"),
        disks          = _build_section(DiskConfig,           raw, "disks"),
        battery        = _build_section(BatteryConfig,        raw, "battery"),
        system_updates = _build_section(SystemUpdatesConfig,  raw, "system_updates"),
        server_check   = _build_section(ServerCheckConfig,  raw, "server_check"),
        network        = _build_section(NetworkConfig,      raw, "network"),
        wan_info       = _build_section(WanInfoConfig,       raw, "wan_info"),
        machine        = machine or "",
    )
    # graph_width (the graphs PNG width) tracks the resolved view_width, so it's
    # derived by apply_canonical_width once the canonical is known — not here, where
    # view_width is still the bare floor. Its default stands until then.
    _drop_unknown_items(cfg)
    return cfg


def _drop_items(layout: ViewLayout, bad: set[str], what: str) -> None:
    """Remove `bad` from every section of `layout` and say so once on stderr.
    An emptied section is left in place — the render collapses empty ones on
    its own."""
    if not bad:
        return
    for sec in layout.sections:
        sec.items = [it for it in sec.items if it not in bad]
    import sys
    print(f"[config] {what}, dropped: {', '.join(sorted(bad))}", file=sys.stderr, flush=True)


def _drop_unknown_items(cfg: Config) -> None:
    """Drop items listed in sections but not recognized (a typo in the toml):
    the item registry is the canonical set of names. Separators are section
    entries rather than items, so unknown_item_names spares them. Local import
    so the config schema isn't coupled to the registry at module level."""
    from registry import unknown_item_names
    _drop_items(cfg.view, unknown_item_names(cfg.view.item_set()), "unknown items")
