"""Self-contained SVG figures: no plotting dependency, Apple-clean style.

Layout contract (enforced by tests/test_figures.py):
- every text element is >= FONT_MIN px in a 760-wide viewBox (legible when
  GitHub renders at phone width ~390 px);
- every text element fits inside the canvas: estimated width
  (0.62 x font-size x characters) plus its anchor must stay within
  [0, 760] x [0, height], so long titles get shortened or split by the
  callers instead of clipping;
- no label may sit where another label's row lives.
Builders are pure functions of their inputs - reruns are byte-identical.
"""
import os

VIEW_W = 760
FONT_MIN = 22
INK, SUB, GRID, AXIS = "#1d1d1f", "#6e6e73", "#e5e5ea", "#d2d2d7"
BLUE, ORANGE, GRAY, GREEN, RED = "#0a84ff", "#ff9f0a", "#8e8e93", "#30d158", "#ff453a"
FONT = "-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'Helvetica Neue', Arial, sans-serif"
SEGMENT_COLORS = {"persuadable": GREEN, "sure_thing": ORANGE,
                  "lost_cause": RED, "other": GRAY}
SEGMENT_LABELS = {"persuadable": "persuadables", "sure_thing": "sure things",
                  "lost_cause": "lost causes", "other": "others"}
STRATEGY_COLORS = {"uplift": BLUE, "propensity": ORANGE, "blanket": GRAY}
STRATEGY_LABELS = {"uplift": "Uplift ranking", "propensity": "Propensity ranking",
                   "blanket": "Blanket (random)"}


def _esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _text(x, y, s, size, fill=INK, anchor="start", weight="normal"):
    return ('<text x="%.1f" y="%.1f" font-size="%d" fill="%s" text-anchor="%s" '
            'font-weight="%s" font-family="%s">%s</text>'
            % (x, y, size, fill, anchor, weight, FONT, _esc(s)))


def _svg(body, height):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" '
            'width="%d" height="%d" role="img">\n%s\n</svg>\n'
            % (VIEW_W, height, VIEW_W, height, body))


def _text_width(s, size):
    """The same estimate the bounds test enforces (0.62 x size x chars)."""
    return 0.62 * size * len(str(s))


def _subtitle_lines(subtitle):
    """One line if the subtitle fits the canvas, else two balanced lines -
    the bounds contract forbids clipping, so long strings wrap instead."""
    if _text_width(subtitle, 22) <= VIEW_W - 24:
        return [str(subtitle)]
    words = str(subtitle).split(" ")
    best, best_diff = None, None
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        diff = abs(_text_width(a, 22) - _text_width(b, 22))
        if best is None or diff < best_diff:
            best, best_diff = (a, b), diff
    return [best[0], best[1]]


def _nice_step(axis_max):
    """Largest ladder step that keeps the axis at <= 5 tick labels."""
    for step in (1, 2, 2.5, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000):
        if axis_max / step <= 5:
            return step
    return 1000


def qini_svg(curves, out_path, title, subtitle):
    """curves: list of (strategy, [(coupons, gain), ...]).

    The y axis extends below zero (a strategy whose cumulative gain dips
    negative stays inside the plot with a scale, instead of hanging below
    the axis line with none), and the legend sits OUTSIDE the plot, above
    it, so no curve can cross it."""
    sub_lines = _subtitle_lines(subtitle)
    left, bottom = 80, 86
    parts = [_text(VIEW_W / 2, 42, title, 30, anchor="middle", weight="600")]
    for i, line in enumerate(sub_lines):
        parts.append(_text(VIEW_W / 2, 72 + 30 * i, line, 22, fill=SUB,
                           anchor="middle"))
    ly = 72 + 30 * (len(sub_lines) - 1) + 34
    for i, (name, _) in enumerate(curves):
        parts.append('<rect x="%.1f" y="%.1f" width="18" height="18" rx="4" fill="%s"/>'
                     % (left + 18, ly + 32 * i, STRATEGY_COLORS[name]))
        parts.append(_text(left + 46, ly + 32 * i + 15, STRATEGY_LABELS[name], 22))
    top = ly + 32 * len(curves) + 16
    plot_w, plot_h = VIEW_W - left - 40, 240
    h = top + plot_h + bottom
    x_max = max(max(x for x, _ in pts) for _, pts in curves)
    y_max = max(1.0, max(max(g for _, g in pts) for _, pts in curves)) * 1.08
    y_min = min(0.0, min(min(g for _, g in pts) for _, pts in curves)) * 1.15

    def px(v):
        return left + plot_w * (v / x_max)

    def py(g):
        return top + plot_h * (1 - (g - y_min) / (y_max - y_min))

    step = _nice_step(y_max - y_min)
    tick = (int(y_min // step) + 1) * step
    while tick <= y_max + 1e-9:
        parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1"/>'
                     % (left, py(tick), left + plot_w, py(tick), GRID))
        parts.append(_text(left - 12, py(tick) + 7, "%d" % round(tick), 22,
                           fill=SUB, anchor="end"))
        tick += step
    x_step = _nice_step(x_max)
    xx = x_step
    while xx <= x_max + 1e-9:
        parts.append(_text(px(xx), top + plot_h + 32, "%d" % round(xx), 22,
                           fill=SUB, anchor="middle"))
        xx += x_step
    # the zero line is the x axis; a grid frame closes the negative band
    parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.5"/>'
                 % (left, py(0), left + plot_w, py(0), AXIS))
    parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.5"/>'
                 % (left, top, left, top + plot_h, AXIS))
    parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1"/>'
                 % (left, top + plot_h, left + plot_w, top + plot_h, GRID))
    for name, pts in curves:
        color = STRATEGY_COLORS[name]
        poly = " ".join("%.1f,%.1f" % (px(x), py(g)) for x, g in pts)
        parts.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="4" '
                     'stroke-linejoin="round" stroke-linecap="round"/>' % (poly, color))
    parts.append(_text(left + plot_w / 2, h - 12,
                       "coupons sent  ->  incremental conversions",
                       22, fill=SUB, anchor="middle"))
    _write(out_path, _svg("\n".join(parts), h))


def allocation_svg(strategy_allocs, out_path, title, subtitle):
    """strategy_allocs: {strategy: {segment: share, 'coupons': n}} - one stacked bar each."""
    sub_lines = _subtitle_lines(subtitle)
    extra = 30 * (len(sub_lines) - 1)
    h, top = 500 + extra, 124 + extra
    bar_w, bar_h, gap = 140, 230, 78
    n = len(strategy_allocs)
    total_w = n * bar_w + (n - 1) * gap
    x0 = (VIEW_W - total_w) / 2
    parts = [_text(VIEW_W / 2, 42, title, 30, anchor="middle", weight="600")]
    for i, line in enumerate(sub_lines):
        parts.append(_text(VIEW_W / 2, 72 + 30 * i, line, 22, fill=SUB,
                           anchor="middle"))
    lx = x0
    for label in ["persuadable", "sure_thing", "lost_cause", "other"]:
        parts.append('<rect x="%.1f" y="%.1f" width="18" height="18" rx="4" fill="%s"/>' % (lx, 90 + extra, SEGMENT_COLORS[label]))
        parts.append(_text(lx + 26, 105 + extra, SEGMENT_LABELS[label], 22))
        lx += 26 + 11.0 * len(SEGMENT_LABELS[label]) + 34
    for i, (strategy, alloc) in enumerate(strategy_allocs.items()):
        bx = x0 + i * (bar_w + gap)
        y = top + bar_h
        for label in ["persuadable", "sure_thing", "lost_cause", "other"]:
            share = alloc.get(label, 0.0)
            if share <= 0:
                continue
            band = bar_h * share
            y -= band
            parts.append('<rect x="%.1f" y="%.1f" width="%d" height="%.1f" fill="%s"/>'
                         % (bx, y, bar_w, band, SEGMENT_COLORS[label]))
            if band >= 34:
                parts.append(_text(bx + bar_w / 2, y + band / 2 + 8,
                                   "%.0f%%" % (100 * share), 24, fill="#ffffff",
                                   anchor="middle", weight="600"))
        parts.append(_text(bx + bar_w / 2, top + bar_h + 40,
                           strategy.capitalize(), 24, anchor="middle", weight="600"))
        parts.append(_text(bx + bar_w / 2, top + bar_h + 70,
                           "%d coupons" % alloc.get("coupons", 0), 22, fill=SUB, anchor="middle"))
    parts.append(_text(VIEW_W / 2, h - 16,
                       "who receives the coupons, by true segment",
                       22, fill=SUB, anchor="middle"))
    _write(out_path, _svg("\n".join(parts), h))


def calibration_svg(rows, out_path, title, subtitle):
    """rows: [{segment, n, predicted_uplift_pp, actual_uplift_pp, actual_uplift_se_pp}]"""
    sub_lines = _subtitle_lines(subtitle)
    extra = 30 * (len(sub_lines) - 1)
    h, top = 520 + extra, 132 + extra
    left = 100
    bar_h = 200
    group_w = (VIEW_W - left - 20) / len(rows)
    bar_w = 48
    peak = max(6.0, max(max(r["predicted_uplift_pp"],
                           abs(r["actual_uplift_pp"]) + r["actual_uplift_se_pp"])
                        for r in rows)) * 1.2
    y0 = top + bar_h  # y of 0 pp
    parts = [_text(VIEW_W / 2, 42, title, 30, anchor="middle", weight="600")]
    for i, line in enumerate(sub_lines):
        parts.append(_text(VIEW_W / 2, 72 + 30 * i, line, 22, fill=SUB,
                           anchor="middle"))
    parts.append('<rect x="%.1f" y="%.1f" width="18" height="18" rx="4" fill="%s" opacity="0.45"/>' % (left, 92 + extra, BLUE))
    parts.append(_text(left + 26, 107 + extra, "predicted by the model", 22))
    parts.append('<rect x="%.1f" y="%.1f" width="18" height="18" rx="4" fill="%s"/>' % (left + 280, 92 + extra, INK))
    parts.append(_text(left + 306, 107 + extra, "measured on the holdout", 22))
    parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.5"/>'
                 % (left, y0, VIEW_W - 10, y0, AXIS))
    parts.append(_text(left - 12, y0 + 7, "0", 22, fill=SUB, anchor="end"))
    # top tick label inside the plot so nothing hangs off the left edge
    parts.append(_text(left + 8, top + 8, "+%.0f pp" % peak, 22, fill=SUB))
    for i, r in enumerate(rows):
        gx = left + 10 + i * group_w
        pred_x = gx + group_w / 2 - bar_w - 4
        act_x = gx + group_w / 2 + 4
        pred_h = bar_h * (r["predicted_uplift_pp"] / peak)
        parts.append('<rect x="%.1f" y="%.1f" width="%d" height="%.1f" fill="%s" opacity="0.45"/>'
                     % (pred_x, y0 - pred_h, bar_w, pred_h, BLUE))
        parts.append(_text(pred_x + bar_w / 2, y0 - pred_h - 8,
                           "%.1f" % r["predicted_uplift_pp"], 22, fill=BLUE, anchor="middle"))
        act_h = bar_h * (abs(r["actual_uplift_pp"]) / peak)
        act_y = y0 - act_h if r["actual_uplift_pp"] >= 0 else y0
        parts.append('<rect x="%.1f" y="%.1f" width="%d" height="%.1f" fill="%s"/>'
                     % (act_x, act_y, bar_w, max(act_h, 1.0), INK))
        se_h = bar_h * (r["actual_uplift_se_pp"] / peak)
        mid_y = act_y + max(act_h, 1.0) / 2
        parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="3"/>'
                     % (act_x + bar_w / 2, mid_y - se_h, act_x + bar_w / 2, mid_y + se_h, INK))
        if r["actual_uplift_pp"] >= 0:
            parts.append(_text(act_x + bar_w / 2, act_y - 10,
                               "%.1f" % r["actual_uplift_pp"], 22, anchor="middle", weight="600"))
        else:
            # negative values get their label just under the zero line, on
            # their own row; the segment label row sits further down
            parts.append(_text(act_x + bar_w / 2, y0 + 30,
                               "%.1f" % r["actual_uplift_pp"], 22, anchor="middle", weight="600"))
        parts.append(_text(gx + group_w / 2, y0 + 62,
                           SEGMENT_LABELS[r["segment"]], 24, anchor="middle", weight="600"))
        parts.append(_text(gx + group_w / 2, y0 + 90,
                           "n = %d" % r["n"], 22, fill=SUB, anchor="middle"))
    parts.append(_text(VIEW_W / 2, h - 16,
                       "uplift in percentage points, by true segment",
                       22, fill=SUB, anchor="middle"))
    _write(out_path, _svg("\n".join(parts), h))


def _write(out_path, content):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(content)
