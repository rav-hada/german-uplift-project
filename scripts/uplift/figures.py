"""Self-contained SVG figures: no plotting dependency, Apple-clean style.

Every text element is >= FONT_MIN px in a 760-wide viewBox, so the figures
stay legible when GitHub renders them at phone width (~390 px). Builders
are pure functions of their inputs - reruns are byte-identical.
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


def _nice_step(value):
    for step in (1, 2, 2.5, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000):
        if value / step <= 5:
            return step
    return 1000


def qini_svg(curves, out_path, title, subtitle):
    """curves: list of (strategy, [(coupons, gain), ...])."""
    h, left, top, bottom = 430, 80, 96, 64
    plot_w, plot_h = VIEW_W - left - 24, h - top - bottom
    x_max = max(max(x for x, _ in pts) for _, pts in curves)
    y_max = max(1.0, max(max(g for _, g in pts) for _, pts in curves)) * 1.08
    parts = [_text(VIEW_W / 2, 44, title, 30, anchor="middle", weight="600"),
             _text(VIEW_W / 2, 74, subtitle, 22, fill=SUB, anchor="middle")]
    y_step = _nice_step(y_max / 4)
    yy = 0.0
    while yy <= y_max + 1e-9:
        py = top + plot_h * (1 - yy / y_max)
        parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1"/>'
                     % (left, py, left + plot_w, py, GRID))
        parts.append(_text(left - 12, py + 7, "%d" % round(yy), 22, fill=SUB, anchor="end"))
        yy += y_step
    x_step = _nice_step(x_max / 5)
    xx = 0.0
    while xx <= x_max + 1e-9:
        px = left + plot_w * (xx / x_max)
        parts.append(_text(px, top + plot_h + 34, "%d" % round(xx), 22, fill=SUB, anchor="middle"))
        xx += x_step
    parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.5"/>'
                 % (left, top, left, top + plot_h, AXIS))
    parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.5"/>'
                 % (left, top + plot_h, left + plot_w, top + plot_h, AXIS))
    for name, pts in curves:
        color = STRATEGY_COLORS[name]
        poly = " ".join("%.1f,%.1f" % (left + plot_w * (x / x_max),
                                       top + plot_h * (1 - g / y_max))
                        for x, g in pts)
        parts.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="4" '
                     'stroke-linejoin="round" stroke-linecap="round"/>' % (poly, color))
    ly = top + 40
    for name, _ in curves:
        color = STRATEGY_COLORS[name]
        parts.append('<rect x="%.1f" y="%.1f" width="18" height="18" rx="4" fill="%s"/>' % (left + 16, ly, color))
        parts.append(_text(left + 44, ly + 15, STRATEGY_LABELS[name], 22))
        ly += 32
    parts.append(_text(left + plot_w / 2, h - 16,
                       "coupons sent (holdout, ranked by each strategy)  ->  incremental conversions",
                       22, fill=SUB, anchor="middle"))
    _write(out_path, _svg("\n".join(parts), h))


def allocation_svg(strategy_allocs, out_path, title, subtitle):
    """strategy_allocs: {strategy: {segment: share, 'coupons': n}} - one stacked bar each."""
    h, top = 410, 124
    bar_w, bar_h, gap = 140, 230, 78
    n = len(strategy_allocs)
    total_w = n * bar_w + (n - 1) * gap
    x0 = (VIEW_W - total_w) / 2
    parts = [_text(VIEW_W / 2, 44, title, 30, anchor="middle", weight="600"),
             _text(VIEW_W / 2, 74, subtitle, 22, fill=SUB, anchor="middle")]
    lx = x0
    for label in ["persuadable", "sure_thing", "lost_cause", "other"]:
        color = SEGMENT_COLORS[label]
        text = SEGMENT_LABELS[label]
        parts.append('<rect x="%.1f" y="%.1f" width="18" height="18" rx="4" fill="%s"/>' % (lx, 92, color))
        parts.append(_text(lx + 26, 107, text, 22))
        lx += 26 + 9.6 * len(text) + 34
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
        parts.append(_text(bx + bar_w / 2, top + bar_h + 36,
                           strategy.capitalize(), 24, anchor="middle", weight="600"))
        parts.append(_text(bx + bar_w / 2, top + bar_h + 66,
                           "%d coupons" % alloc.get("coupons", 0), 22, fill=SUB, anchor="middle"))
    parts.append(_text(VIEW_W / 2, h - 14,
                       "who actually receives the coupons, by the world's true segments",
                       22, fill=SUB, anchor="middle"))
    _write(out_path, _svg("\n".join(parts), h))


def calibration_svg(rows, out_path, title, subtitle):
    """rows: [{segment, n, predicted_uplift_pp, actual_uplift_pp, actual_uplift_se_pp}]"""
    h, top = 430, 132
    group_w, bar_w, bar_h = 168, 48, 220
    x0 = (VIEW_W - len(rows) * group_w) / 2 + 6
    peak = max(6.0, max(max(r["predicted_uplift_pp"],
                           abs(r["actual_uplift_pp"]) + r["actual_uplift_se_pp"])
                        for r in rows)) * 1.2
    y0 = top + bar_h  # y of 0 pp
    parts = [_text(VIEW_W / 2, 44, title, 30, anchor="middle", weight="600"),
             _text(VIEW_W / 2, 74, subtitle, 22, fill=SUB, anchor="middle")]
    parts.append('<rect x="%.1f" y="%.1f" width="18" height="18" rx="4" fill="%s" opacity="0.45"/>' % (x0, 94, BLUE))
    parts.append(_text(x0 + 26, 109, "predicted by the model", 22))
    parts.append('<rect x="%.1f" y="%.1f" width="18" height="18" rx="4" fill="%s"/>' % (x0 + 270, 94, INK))
    parts.append(_text(x0 + 296, 109, "measured on the holdout (±SE)", 22))
    parts.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="1.5"/>'
                 % (x0 - 24, y0, x0 + len(rows) * group_w, y0, AXIS))
    parts.append(_text(x0 - 32, y0 + 7, "0", 22, fill=SUB, anchor="end"))
    parts.append(_text(x0 - 32, top + 8, "+%.0f pp" % peak, 22, fill=SUB, anchor="end"))
    for i, r in enumerate(rows):
        gx = x0 + i * group_w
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
        parts.append(_text(act_x + bar_w / 2,
                           act_y - 10 if r["actual_uplift_pp"] >= 0 else act_y + max(act_h, 1.0) + 26,
                           "%.1f" % r["actual_uplift_pp"], 22, anchor="middle", weight="600"))
        parts.append(_text(gx + group_w / 2, top + bar_h + 36,
                           SEGMENT_LABELS[r["segment"]], 24, anchor="middle", weight="600"))
        parts.append(_text(gx + group_w / 2, top + bar_h + 66,
                           "n = %d" % r["n"], 22, fill=SUB, anchor="middle"))
    _write(out_path, _svg("\n".join(parts), h))


def _write(out_path, content):
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(content)
