"""cpu_core_max — the busiest core, next to the averaged cpu_usage.

The regression this guards: cpu_usage is a machine-wide average from /proc/stat,
so one thread pinned at 100% shows as ~8% on a 12-thread machine (measured on
Firebat: `taskset -c 0 yes` → widget 8-11%, core 0 at 100%, package 60 → 92 °C
in 7 s). The peak-core row is what makes that visible without htop.
"""
import pytest

from config import Config, Section, ViewLayout
from formatter import PanelFormatter
from sensors import HardwareInfo, Readings, _peak_core


def _hw() -> HardwareInfo:
    return HardwareInfo(
        cpu_temp_path=None, cpu_freq_path=None, hd_temp_paths={}, fan_paths={},
        battery_sys_ids=[], has_nvidia=False, intel_gpu_freq_path=None, intel_gpu_pci=None,
        net_device="eno1", disk_io_device="nvme0n1", cpu_count=12,
        cpu_turbo_supported=False, has_backlight=False, has_wifi=False,
    )


def _fmt(*items) -> PanelFormatter:
    cfg = Config()
    cfg.view = ViewLayout(sections=[Section(key="cpumem", title="CPU & MEM", items=list(items))])
    return PanelFormatter(cfg, hw=_hw())


# ── the extraction ────────────────────────────────────────────────────────────

def test_peak_core_picks_the_pinned_core_not_the_average():
    usage = [0, 0, 0, 100, 3, 0, 0, 0, 0, 0, 0, 1]
    assert _peak_core(usage) == (100, 3)


def test_peak_core_reports_its_index_so_the_row_can_name_it():
    assert _peak_core([5, 5, 42, 5]) == (42, 2)


def test_peak_core_first_index_wins_on_a_tie():
    assert _peak_core([100, 100]) == (100, 0)


@pytest.mark.parametrize("usage", [None, []])
def test_peak_core_without_a_read_is_none(usage):
    assert _peak_core(usage) == (None, None)


# ── the row ───────────────────────────────────────────────────────────────────

def _visible_row(out: str) -> str:
    """Visible text of the cpu_core_max row (label text is empty here: these tests
    build a bare Config, so labels come from the shipped lang file only)."""
    import html as H, re
    body = re.search(r'<div>(?:(?!</div>).)*item-cpu_core_max(?:(?!</div>).)*</div>', out, re.S)
    assert body, "no cpu_core_max row in the render"
    return H.unescape(re.sub(r"<[^>]*>", "", body.group(0))).replace("\xa0", " ")


def test_row_names_the_core_and_colors_the_number():
    fmt = _fmt("cpu_core_max")
    out = fmt.format_view(Readings(cpu_core_max=100, cpu_core_max_id=3), css="")
    assert "cpu 3" in _visible_row(out)        # two places: the strip must not jump
    assert "100%" in out
    assert "crit" in out                       # [70, 90] → 100% is the high band


def test_row_without_per_core_data_shows_the_empty_value():
    fmt = _fmt("cpu_core_max")
    out = fmt.format_view(Readings(cpu_core_max=None), css="")
    assert "--" in out
    assert "cpu " not in _visible_row(out)     # no invented core name


def test_idle_peak_is_not_colored_as_a_problem():
    fmt = _fmt("cpu_core_max")
    out = fmt.format_view(Readings(cpu_core_max=4, cpu_core_max_id=7), css="")
    assert "cpu 7" in _visible_row(out) and "4%" in out
    assert "crit" not in out and "warn" not in out


def test_label_is_the_shipped_english_word():
    """The label is i18n, not code: the shipped lang/en.toml must name the item,
    otherwise the row renders with an empty label (config.labels.get → "")."""
    import config as _config
    labels = _config.load_config().labels
    assert labels.get("cpu_core_max") == "Peak core"


def test_core_name_keeps_one_width_from_9_to_10():
    """Single-digit cores are padded to two places: "cpu 9" and "cpu10" are the
    same width, so the strip does not shift a character as the busy core crosses
    the 9 -> 10 boundary (it would jump on every 10th core otherwise)."""
    fmt = _fmt("cpu_core_max")
    nine = fmt.format_view(Readings(cpu_core_max=50, cpu_core_max_id=9), css="")
    ten = fmt.format_view(Readings(cpu_core_max=50, cpu_core_max_id=10), css="")
    assert "cpu 9" in _visible_row(nine)
    assert "cpu10" in _visible_row(ten)
    assert len(_visible_row(nine)) == len(_visible_row(ten))
