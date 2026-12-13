"""The CLOSED set of row forms — the "how" axis of an item, separate from the
"what" axis (the metrics, in metrics.py).

    Form   : the user's choice in the toml (after the colon, `cpu_usage:spark`).
    Shape  : a row skeleton, only for the metrics that have their OWN
             (metrics.intrinsic_shape: net_speed/disk_io's DUO,
             top_process's TRIPLE_L). Generic forms don't carry one: how a row
             is actually laid out is read off its cells by mono_render._plan_row
             (see docs/LAYOUT.md), so a Form→Shape table here would be a second
             source of truth free to drift from the serializer.

The INTRINSIC trims of a single metric (cpu_freq's turbo, disk_usage's GB,
battery's rate) are NOT forms in this menu: they're that metric's own
rendering and live in metrics.py. Only the generic forms — the ones
applicable to several metrics — live here.
"""
from __future__ import annotations

from enum import Enum


class Shape(Enum):
    """The skeleton of a metric with its own intrinsic rendering — the value of
    metrics.Metric.intrinsic_shape, which marks a metric as taking no form from
    the menu. Only the two skeletons such a metric actually uses are listed:
    the generic forms don't name a Shape (see the module docstring)."""
    TRIPLE_L = "triple_l"  # label · left-aligned aux · value (top_process)
    DUO      = "duo"       # two pairs on the same row (net_speed, disk_io)


class Form(Enum):
    """The closed menu of generic forms, written after the colon in the toml."""
    VALUE         = "value"          # the number — the default (no suffix)
    BAR           = "bar"            # full bar/column (adapts to orientation)
    SPARK         = "spark"          # block spark
    BRAILLE       = "braille"        # braille spark
    SPARK_VALUE   = "spark_value"    # number + spark alongside
    BRAILLE_VALUE = "braille_value"  # number + braille alongside
    BAR_SPARK     = "bar_spark"      # "now" bar + "history" spark
    BAR_BRAILLE   = "bar_braille"    # "now" bar + "history" braille
    PAIR          = "pair"           # multiple instances, two-per-row


# ── token parsing ─────────────────────────────────────────────────────────────

def form_from_token(token: str) -> Form:
    """Resolve the piece after the colon (`cpu_usage:spark_value` -> SPARK_VALUE).
    Empty/absent = VALUE. Raises ValueError on an unknown token, so a typo in
    the toml shows up right away instead of vanishing silently."""
    if not token:
        return Form.VALUE
    try:
        return Form(token)
    except ValueError:
        raise ValueError(f"unknown form: {token!r}") from None
