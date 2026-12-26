"""
Table-free monospace serializer for the view and the vertical panel.

Qt Quick's *live* RichText engine re-runs full <table> column-balancing on
every content change, super-linear in table size (measured — see the
pirostats project memory). It bites hardest on the view: while the popup
is open and refreshing every poll, that cost dominated at ~20% plasmashell
CPU. The vertical panel pays a much smaller version of the same tax every
poll, 24/7 (fewer, smaller tables), so it's routed here too. The horizontal
panel is already table-free (inline spans in render_model).

Because both use a monospace font (a Nerd Font Mono), the exact same column
alignment the tables produced can be computed once in Python with &nbsp;
padding instead of by Qt's layout engine every frame.

Visual contract:
  - labels / left cells: left-aligned, padded to per-block column widths;
  - value cells: right-aligned to a single shared right edge across the WHOLE
    block list, so every block's right edge lines up with all the others;
  - net_speed/disk_io paired rows split into two ~50% halves; spanning rows
    (bars/sparks) stay left; titles are left-aligned;
  - separators reuse render_model's helper (_separator_rule_html, a plain
    <div>). No <table> is emitted anywhere here.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from render_model import (
    Block,
    Cell,
    Row,
    _cell_role,
    _separator_rule_html,
    cell_inner,
    visible_width as _visible_width,
)


def _pad(n: int) -> str:
    """n non-breaking spaces, wrapped in a .gap span so structural inter-cell
    and inter-column padding is role-tagged like every real cell: invisible in
    normal rendering (no .gap rule paints it), but targetable by the inspection
    overlay to reveal the gaps between coloured cells. Regular spaces would be
    collapsed by the rich text engine, destroying the alignment, hence &nbsp;.
    The wrapping is transparent to the width math: _visible_width strips the
    tag and counts the &nbsp; entities just the same."""
    return f'<span class="gap">{"&nbsp;" * n}</span>' if n > 0 else ""


def _cell_width(cell: Cell) -> int:
    """On-screen monospace footprint of a whole cell: real content plus its
    structural pad_left/pad_right. The padding takes columns in the layout but
    is kept out of `text`, so it must be added back here for the column math."""
    return cell.pad_left + _visible_width(cell.text) + cell.pad_right


def _span(cell: Cell) -> str:
    """Wrap a cell's content (with pad_left/pad_right materialized via
    cell_inner) in its CSS class span (color/role). The text may already
    contain its own nested spans (bar/spark segments) — fine."""
    inner = cell_inner(cell)
    return f'<span class="{cell.css_class}">{inner}</span>' if cell.css_class else inner


# ── Row layout plan (pass 1) ─────────────────────────────────────────────────

@dataclass
class _Plan:
    kind: str          # "left" | "rightval" | "twopair"
    natural_width: int
    html: str = ""     # for "left": the full pre-rendered content
    left_html: str = ""    # for "rightval": label (left) column(s)
    left_width: int = 0
    val_html: str = ""     # for "rightval": the right-aligned value cell
    val_width: int = 0
    cells: Optional[Row] = None  # for "twopair": the 4 cells (label,val,label,val)


def _is_two_pair(row: Row) -> bool:
    """net_speed / disk_io: two right-aligned label/value pairs sharing one
    row (Up/Down, Read/Write), each pair in its own half with the value
    right-aligned at the half's edge. Detected by the alternating left/right
    alignment (cells 1 and 3 are the right-aligned values) — distinct from the
    other 4-cell rows (the bar+spark/braille combos) whose 2nd/4th cells are
    left-aligned bars/sparks, not values."""
    return len(row) == 4 and row[1].align == "right" and row[3].align == "right"


def _col_widths(block: Block) -> list[int]:
    ncol = max(len(row) for row in block.rows)
    widths = [0] * ncol
    for row in block.rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], _cell_width(cell))
    return widths


def _render_cols(cells: list[Cell], widths: list[int]) -> tuple[str, int]:
    """Render cells each padded to its column width, honoring per-cell
    alignment (right cells padded on the left, others on the right). Columns
    are flush — any gap between them lives in the cell text itself."""
    out = []
    for cell, w in zip(cells, widths):
        pad = w - _cell_width(cell)
        if cell.align == "right":
            out.append(_pad(pad) + _span(cell))
        else:
            out.append(_span(cell) + _pad(pad))
    return "".join(out), sum(widths)


def _plan_row(row: Row, widths: list[int]) -> _Plan:
    if len(row) == 1:
        cell = row[0]
        # A lone cell (e.g. a section title) renders left-aligned —
        # alignment lives here, not in CSS (text-align has no effect on the
        # already-laid-out span).
        return _Plan(kind="left", natural_width=_cell_width(cell), html=_span(cell))

    if _is_two_pair(row):
        return _Plan(
            kind="twopair",
            natural_width=sum(_cell_width(c) for c in row),
            cells=row,
        )

    last = row[-1]
    if last.align == "right":
        left_html, left_w = _render_cols(row[:-1], widths[:-1])
        val_w = _cell_width(last)
        return _Plan(
            kind="rightval", natural_width=left_w + val_w,
            left_html=left_html, left_width=left_w, val_html=_span(last), val_width=val_w,
        )

    full_html, full_w = _render_cols(row, widths)
    return _Plan(kind="left", natural_width=full_w, html=full_html)


# ── Emit (pass 2) ────────────────────────────────────────────────────────────

def _emit(plan: _Plan, global_width: int) -> str:
    if plan.kind == "twopair":
        # Split the full width in two halves, one label/value pair each, value
        # right-aligned at its half's edge.
        a_lbl, a_val, b_lbl, b_val = plan.cells
        half = global_width // 2
        pad1 = half - _cell_width(a_lbl) - _cell_width(a_val)
        pad2 = (global_width - half) - _cell_width(b_lbl) - _cell_width(b_val)
        return (
            f"<div>{_span(a_lbl)}{_pad(pad1)}{_span(a_val)}"
            f"{_span(b_lbl)}{_pad(pad2)}{_span(b_val)}</div>"
        )
    if plan.kind == "rightval":
        mid = global_width - plan.left_width - plan.val_width
        return f"<div>{plan.left_html}{_pad(mid)}{plan.val_html}</div>"
    return f"<div>{plan.html}</div>"


def _effective_widths(blocks: list[Block]) -> list[list[int]]:
    """Per-block column widths, with the aux column stretched to one view-wide
    right edge.

    Blocks exist so rows of different shapes never share a column layout, but the
    aux column (strips, GB pairs, the turbo word) should still end on the same
    vertical in every section: a block whose labels are shorter gets a wider aux
    column, keeping `label + aux` constant. The label column itself stays per
    block, so the view does not get wider — only the padding moves."""
    per_block = [_col_widths(block) for block in blocks]

    def has_aux_column(block: Block, bw: list[int]) -> bool:
        return (len(bw) >= 2
                and all(len(row) == 3 and _cell_role(row[1]) == "aux" for row in block.rows))

    aux_end = 0
    for block, bw in zip(blocks, per_block):
        if has_aux_column(block, bw):
            aux_end = max(aux_end, bw[0] + bw[1])
    return [
        [bw[0], max(bw[1], aux_end - bw[0]), bw[2]]
        if has_aux_column(block, bw) else bw
        for block, bw in zip(blocks, per_block)
    ]


def global_width_of(blocks: list[Block], min_width: int = 0) -> int:
    """The shared monospace column width render_blocks_monospace lays out to —
    the widest natural row, floored by min_width. Exposed so a caller can center
    a footer (the pager) within the same width the body was padded to, anchored
    to the content instead of the (resize-laggy) widget box."""
    width = min_width
    for block, widths in zip(blocks, _effective_widths(blocks)):
        for row in block.rows:
            width = max(width, _plan_row(row, widths).natural_width)
    return width


def render_blocks_monospace(blocks: list[Block], min_width: int = 0) -> str:
    # Pass 1: lay out every row, recording the widest natural line — that
    # width becomes the shared right edge all value cells align to.
    laid_out: list[tuple[Optional[str], list[_Plan]]] = []
    global_width = min_width  # floor: keep the surface from shrinking below this
    for block, widths in zip(blocks, _effective_widths(blocks)):
        plans = [_plan_row(row, widths) for row in block.rows]
        for p in plans:
            global_width = max(global_width, p.natural_width)
        laid_out.append((block.separator_size, plans))

    # Pass 2: serialize, right-aligning values to global_width.
    parts: list[str] = []
    for separator_size, plans in laid_out:
        if separator_size is not None:
            parts.append(_separator_rule_html(separator_size))
        parts.extend(_emit(p, global_width) for p in plans)
    return "".join(parts)
