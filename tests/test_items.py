from config import Config, NotificationConfig, Section, ViewLayout
from registry import needed_capabilities, unknown_item_names


_NOTIF_FIELDS = (
    "disk_usage", "disk_smart", "cpu_temp", "gpu_nvidia_temp", "hd_temp",
    "battery_sys", "battery_mouse", "battery_kbd", "server_check", "load_avg",
)


def _cfg(items=(), **notif_on):
    """Config with only the given items and every notification off except those
    in notif_on=True — so needed_capabilities is deterministic and isolable."""
    cfg = Config()
    cfg.view = ViewLayout(sections=[Section(key="m", items=list(items))])
    flags = {f: False for f in _NOTIF_FIELDS}
    flags.update(notif_on)
    cfg.notifications = NotificationConfig(**flags)
    return cfg


# ── needed_capabilities (collection gating) ───────────────────────────────────

def test_cpu_usage_needs_no_dedicated_sensor():
    # cpu_usage/mem_usage live on always-collected readings → no capability
    assert needed_capabilities(_cfg(["cpu_usage", "mem_usage"])) == set()


def test_item_pulls_its_capability():
    assert needed_capabilities(_cfg(["disk_usage"])) == {"disk_usage"}
    assert needed_capabilities(_cfg(["fan_speed"])) == {"fan_speed"}


def test_metric_can_need_multiple_capabilities():
    # cpu_freq shows turbo intrinsically → also needs cpu_turbo
    assert needed_capabilities(_cfg(["cpu_freq"])) == {"cpu_freq", "cpu_turbo"}


def test_form_does_not_change_the_capability():
    # the form doesn't affect the data: cpu_usage:spark_value weighs the same as cpu_usage
    assert needed_capabilities(_cfg(["cpu_usage:spark_value"])) == set()
    assert needed_capabilities(_cfg(["hd_temp:pair"])) == {"hd_temp"}


def test_notification_keeps_sensor_alive_without_the_item():
    # no item, but the cpu_temp notification is on → the sensor is still read
    assert needed_capabilities(_cfg(cpu_temp=True)) == {"cpu_temp"}
    assert "disk_usage" in needed_capabilities(_cfg(disk_usage=True))


def test_unknown_token_contributes_nothing():
    assert needed_capabilities(_cfg(["totally_bogus"])) == set()


def test_gpu_nvidia_metrics_share_one_capability():
    caps = needed_capabilities(_cfg(["gpu_nvidia_temp", "gpu_nvidia_usage"]))
    assert caps == {"gpu_nvidia"}


# ── canonical tokens ───────────────────────────────────────────────────────────

def test_unknown_item_names_flags_bad_metric_and_bad_form():
    assert unknown_item_names(["cpu_usage", "nope"]) == {"nope"}
    assert unknown_item_names(["cpu_usage:bar", "cpu_usage:nope"]) == {"cpu_usage:nope"}
    assert unknown_item_names(["separator_small"]) == set()  # separators are valid
