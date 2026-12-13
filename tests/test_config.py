from config import (
    Surface, _deep_merge, _parse_surface, _resolve_items, detect_machine, load_config,
    apply_canonical_width, Config, TOOLTIP_WIDTH_FLOOR,
)


# ── apply_canonical_width ────────────────────────────────────────────────────

def test_apply_canonical_width_sets_resolved_width():
    cfg = Config()
    apply_canonical_width(cfg, TOOLTIP_WIDTH_FLOOR + 6)
    assert cfg.display.tooltip_width == TOOLTIP_WIDTH_FLOOR + 6


def test_apply_canonical_width_does_not_ratchet():
    cfg = Config()
    apply_canonical_width(cfg, TOOLTIP_WIDTH_FLOOR + 12)
    apply_canonical_width(cfg, TOOLTIP_WIDTH_FLOOR + 4)   # canonical shrank back
    assert cfg.display.tooltip_width == TOOLTIP_WIDTH_FLOOR + 4   # follows down, not stuck


def test_apply_canonical_width_floors_at_builtin_minimum():
    cfg = Config()
    apply_canonical_width(cfg, TOOLTIP_WIDTH_FLOOR - 10)   # sparse config, below the floor
    assert cfg.display.tooltip_width == TOOLTIP_WIDTH_FLOOR


def test_apply_canonical_width_ignores_nonpositive():
    cfg = Config()
    cfg.display.tooltip_width = 42
    apply_canonical_width(cfg, 0)
    assert cfg.display.tooltip_width == 42


# ── _deep_merge ──────────────────────────────────────────────────────────────

def test_deep_merge_override_scalar():
    base = {"a": 1, "b": 2}
    assert _deep_merge(base, {"b": 3}) == {"a": 1, "b": 3}


def test_deep_merge_nested_dicts_merge_recursively():
    base = {"panel": {"cpu_usage": True, "mem_usage": True}}
    override = {"panel": {"mem_usage": False}}
    result = _deep_merge(base, override)
    assert result == {"panel": {"cpu_usage": True, "mem_usage": False}}


def test_deep_merge_does_not_mutate_base():
    base = {"a": {"x": 1}}
    _deep_merge(base, {"a": {"x": 2}})
    assert base == {"a": {"x": 1}}


def test_deep_merge_dict_replaces_non_dict():
    base = {"a": 1}
    override = {"a": {"x": 2}}
    assert _deep_merge(base, override) == {"a": {"x": 2}}


# ── detect_machine ───────────────────────────────────────────────────────────

def test_detect_machine_no_dmi_access_returns_none(monkeypatch):
    def fail_read(self, *a, **kw):
        raise OSError("no permission")
    monkeypatch.setattr("pathlib.Path.read_text", fail_read)
    assert detect_machine({"laptop": {"detect": {"board_contains": "X"}}}) is None


def test_detect_machine_board_contains_match(monkeypatch):
    texts = {"board_name": "ABC-1234 Example Board", "product_name": "Example Laptop 15"}
    monkeypatch.setattr("pathlib.Path.read_text", lambda self: texts[self.name])
    machines = {
        "laptop":  {"detect": {"board_contains": "Example"}},
        "desktop": {"detect": {"board_contains": "Z790"}},
    }
    assert detect_machine(machines) == "laptop"


def test_detect_machine_no_match_returns_none(monkeypatch):
    texts = {"board_name": "Some Board", "product_name": "Some Product"}
    monkeypatch.setattr("pathlib.Path.read_text", lambda self: texts[self.name])
    machines = {"laptop": {"detect": {"board_contains": "Example"}}}
    assert detect_machine(machines) is None


def test_detect_machine_product_contains_match(monkeypatch):
    texts = {"board_name": "Generic Board", "product_name": "ExampleVM 7"}
    monkeypatch.setattr("pathlib.Path.read_text", lambda self: texts[self.name])
    machines = {"vm": {"detect": {"product_contains": "ExampleVM"}}}
    assert detect_machine(machines) == "vm"


def test_detect_machine_ignores_non_dict_entries(monkeypatch):
    texts = {"board_name": "Some Board", "product_name": "Some Product"}
    monkeypatch.setattr("pathlib.Path.read_text", lambda self: texts[self.name])
    machines = {"not_a_machine": "oops"}
    assert detect_machine(machines) is None


# ── Surface / Section parsing ────────────────────────────────────────────────

def test_resolve_items_plain():
    assert _resolve_items({"items": ["a", "b"]}) == ["a", "b"]


def test_resolve_items_add_appends_without_dups_preserving_order():
    sec = {"items": ["a", "b"], "items_add": ["b", "c"]}
    assert _resolve_items(sec) == ["a", "b", "c"]


def test_resolve_items_remove():
    sec = {"items": ["a", "b", "c"], "items_remove": ["b"]}
    assert _resolve_items(sec) == ["a", "c"]


def test_parse_surface_order_drives_sections():
    raw = {
        "order": ["live", "io"],
        "live": {"title": "Live", "items": ["cpu_usage"]},
        "io": {"title": "I/O", "items": ["net_speed"]},
        # not in order → ignored
        "ghost": {"items": ["nope"]},
    }
    s = _parse_surface(raw)
    assert [sec.key for sec in s.sections] == ["live", "io"]
    assert s.sections[0].title == "Live"
    assert s.has("net_speed")
    assert not s.has("nope")
    assert s.item_set() == {"cpu_usage", "net_speed"}


def test_parse_surface_order_add_appends_section():
    raw = {
        "order": ["live"],
        "order_add": ["extra"],
        "live": {"items": ["cpu_usage"]},
        "extra": {"items": ["uptime"]},
    }
    s = _parse_surface(raw)
    assert [sec.key for sec in s.sections] == ["live", "extra"]


def test_surface_has_and_item_set_empty():
    s = Surface()
    assert not s.has("anything")
    assert s.item_set() == set()


# ── _drop_unknown_items ──────────────────────────────────────────────────────

def test_drop_unknown_items_removes_typos(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text(
        "[tooltip]\norder = ['live']\n"
        "[tooltip.live]\nitems = ['cpu_usage', 'cpu_usage:bogus_form', 'totally_bogus']\n")
    cfg = load_config(path)
    assert cfg.tooltip.sections[0].items == ["cpu_usage"]


def test_drop_unknown_items_spares_separators(tmp_path):
    # Separators are section entries, not items: they must survive the guardrail.
    path = tmp_path / "config.toml"
    path.write_text(
        "[tooltip]\norder = ['live']\n"
        "[tooltip.live]\nitems = ['cpu_usage', 'separator_small', 'separator_big', 'nope']\n")
    cfg = load_config(path)
    assert cfg.tooltip.sections[0].items == ["cpu_usage", "separator_small", "separator_big"]


# ── load_config ──────────────────────────────────────────────────────────────

def test_load_config_missing_path_returns_no_machine(tmp_path):
    cfg = load_config(tmp_path / "does-not-exist.toml")
    assert cfg.machine == ""
    assert cfg.tooltip.sections == []


def test_load_config_section_schema(tmp_path):
    toml_text = """
[tooltip]
order = ["live", "system"]
[tooltip.live]
title = "Live"
items = ["cpu_usage:spark_value", "mem_usage:spark_value"]
[tooltip.system]
title = "System"
items = ["uptime", "load_avg", "system_info"]
"""
    path = tmp_path / "config.toml"
    path.write_text(toml_text)
    cfg = load_config(path)
    assert [s.key for s in cfg.tooltip.sections] == ["live", "system"]
    assert cfg.tooltip.has("uptime")
    assert cfg.tooltip.sections[0].title == "Live"


def test_load_config_machine_items_add(tmp_path, monkeypatch):
    # The matching machine block (from the sibling machines.toml) merges its
    # items_add over the base section. Force the match — detection itself is
    # covered by the detect_machine tests above.
    monkeypatch.setattr("config.detect_machine", lambda machines: "desktop")
    (tmp_path / "config.toml").write_text("""
[tooltip]
order = ["live"]
[tooltip.live]
items = ["cpu_usage:spark_value"]
""")
    (tmp_path / "machines.toml").write_text("""
[desktop.tooltip.live]
items_add = ["fan_speed"]
""")
    cfg = load_config(tmp_path / "config.toml")
    live = cfg.tooltip.sections[0]
    assert cfg.machine == "desktop"
    assert live.items == ["cpu_usage:spark_value", "fan_speed"]


def test_load_config_machine_order_add_new_section(tmp_path, monkeypatch):
    monkeypatch.setattr("config.detect_machine", lambda machines: "mymachine")
    (tmp_path / "config.toml").write_text("""
[tooltip]
order = ["live"]
[tooltip.live]
items = ["cpu_usage"]
""")
    (tmp_path / "machines.toml").write_text("""
[mymachine.tooltip]
order_add = ["drives"]
[mymachine.tooltip.drives]
items = ["disk_usage"]
""")
    cfg = load_config(tmp_path / "config.toml")
    assert [s.key for s in cfg.tooltip.sections] == ["live", "drives"]
    assert cfg.tooltip.has("disk_usage")


# ── Item name validation vs. registry (canonical set) ─────────────────────────

def test_unknown_item_names_flags_only_unknowns():
    from registry import unknown_item_names
    assert unknown_item_names(["cpu_usage", "disk_usage", "bogus_item"]) == {"bogus_item"}
    assert unknown_item_names(["cpu_usage", "hd_temp"]) == set()


def test_default_config_has_no_unknown_items():
    """Every item listed in the default config.toml must resolve to a valid item
    (metric:form) — a guardrail against half-added tokens or typos. The canonical
    validator lives in registry."""
    from registry import unknown_item_names
    cfg = load_config(None)
    configured = cfg.tooltip.item_set()
    assert unknown_item_names(configured) == set()


def test_load_config_warns_on_unknown_item(tmp_path, capsys):
    path = tmp_path / "config.toml"
    path.write_text(
        "[tooltip]\norder = ['main']\n\n"
        "[tooltip.main]\nitems = ['cpu_usage', 'totally_not_an_item']\n"
    )
    load_config(path)
    assert "totally_not_an_item" in capsys.readouterr().err
