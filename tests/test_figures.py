"""Figures: deterministic, self-contained, and legible at phone width."""
import xml.etree.ElementTree as ET

from uplift import figures

CURVES = [
    ("uplift", [(0, 0), (50, 12), (100, 24), (150, 30), (200, 33)]),
    ("propensity", [(0, 0), (50, 1), (100, 2), (150, 3), (200, 3)]),
    ("blanket", [(0, 0), (50, 4), (100, 7), (150, 10), (200, 13)]),
]
ALLOCS = {
    "uplift": {"persuadable": 0.71, "sure_thing": 0.11, "lost_cause": 0.03,
               "other": 0.15, "coupons": 400},
    "propensity": {"persuadable": 0.02, "sure_thing": 0.91, "lost_cause": 0.01,
                   "other": 0.06, "coupons": 400},
    "blanket": {"persuadable": 0.04, "sure_thing": 0.47, "lost_cause": 0.08,
                "other": 0.41, "coupons": 400},
}
CALIBRATION = [
    {"segment": "persuadable", "n": 146, "predicted_uplift_pp": 47.2,
     "actual_uplift_pp": 50.1, "actual_uplift_se_pp": 4.2},
    {"segment": "sure_thing", "n": 1024, "predicted_uplift_pp": 1.9,
     "actual_uplift_pp": 2.3, "actual_uplift_se_pp": 1.7},
    {"segment": "lost_cause", "n": 260, "predicted_uplift_pp": 0.4,
     "actual_uplift_pp": -0.5, "actual_uplift_se_pp": 1.1},
    {"segment": "other", "n": 2570, "predicted_uplift_pp": 0.6,
     "actual_uplift_pp": 0.2, "actual_uplift_se_pp": 0.9},
]


def _texts(svg_content):
    root = ET.fromstring(svg_content)
    ns = "{http://www.w3.org/2000/svg}"
    return root.findall(".//" + ns + "text")


def _build_all(out_dir):
    figures.qini_svg(CURVES, str(out_dir / "q.svg"), "title", "subtitle")
    figures.allocation_svg(ALLOCS, str(out_dir / "alloc.svg"), "title", "subtitle")
    figures.calibration_svg(CALIBRATION, str(out_dir / "cal.svg"), "title", "subtitle")


def test_figures_are_deterministic(tmp_path):
    _build_all(tmp_path)
    first = {p.name: p.read_text() for p in sorted(tmp_path.glob("*.svg"))}
    for p in tmp_path.glob("*.svg"):
        p.unlink()
    _build_all(tmp_path)
    second = {p.name: p.read_text() for p in sorted(tmp_path.glob("*.svg"))}
    assert first == second


def test_all_text_legible_at_phone_width(tmp_path):
    _build_all(tmp_path)
    for path in sorted(tmp_path.glob("*.svg")):
        root = ET.fromstring(path.read_text())
        assert root.get("viewBox").startswith("0 0 760 ")
        for text in _texts(path.read_text()):
            size = int(text.get("font-size"))
            rendered = size * 390 / 760.0  # GitHub at phone width
            assert rendered >= 11.0, "text too small at phone width in %s" % path


def test_all_text_fits_inside_the_canvas(tmp_path):
    """Regression guard for the clipping Gauge found: every text's estimated
    extent (0.62 x font-size x characters, anchor-aware) must stay inside
    the canvas - long strings must be shortened or split by the builders."""
    _build_all(tmp_path)
    for path in sorted(tmp_path.glob("*.svg")):
        root = ET.fromstring(path.read_text())
        height = float(root.get("height"))
        for text in _texts(path.read_text()):
            size = float(text.get("font-size"))
            content = "".join(text.itertext())
            est = 0.62 * size * len(content)
            x = float(text.get("x"))
            y = float(text.get("y"))
            anchor = text.get("text-anchor", "start")
            left = x - est if anchor == "end" else (x - est / 2 if anchor == "middle" else x)
            right = left + est
            assert left >= -0.5 and right <= 760.5, \
                "text may clip horizontally in %s: %r" % (path.name, content)
            assert y - 0.75 * size >= -0.5 and y <= height + 0.5, \
                "text may clip vertically in %s: %r" % (path.name, content)


def test_no_external_references_and_no_bad_numbers(tmp_path):
    _build_all(tmp_path)
    for path in sorted(tmp_path.glob("*.svg")):
        content = path.read_text()
        assert "http://www.w3.org/2000/svg" in content  # namespace only
        assert "href" not in content
        for text in _texts(content):
            joined = "".join(text.itertext())
            assert "nan" not in joined.lower()
            assert "inf" not in joined.lower()


def test_allocation_shown_with_coupon_counts(tmp_path):
    figures.allocation_svg(ALLOCS, str(tmp_path / "alloc.svg"), "t", "s")
    content = (tmp_path / "alloc.svg").read_text()
    assert "400 coupons" in content
    assert "persuadables" in content and "sure things" in content


def test_calibration_shows_segment_labels(tmp_path):
    figures.calibration_svg(CALIBRATION, str(tmp_path / "cal.svg"), "t", "s")
    content = (tmp_path / "cal.svg").read_text()
    for label in ("persuadables", "sure things", "lost causes", "others"):
        assert label in content


def test_simulated_world_label_on_every_figure(tmp_path):
    """Regression guard: the verifier found all three figures had lost the
    'Simulated world' label - a figure shared alone no longer says the
    data is synthetic. The qini subtitle also says the axis is cumulative."""
    figures.qini_svg(CURVES, str(tmp_path / "q.svg"), "t",
                     "Simulated world · cumulative incremental conversions (holdout)")
    figures.allocation_svg(ALLOCS, str(tmp_path / "alloc.svg"), "t",
                           "Simulated world · true segments from the generator's hidden rules")
    figures.calibration_svg(CALIBRATION, str(tmp_path / "cal.svg"), "t",
                            "Simulated world · by true segment (holdout, ±SE)")
    for path in sorted(tmp_path.glob("*.svg")):
        content = path.read_text()
        assert "Simulated world" in content, path.name
    qini = (tmp_path / "q.svg").read_text()
    # the subtitle wraps to two lines: "Simulated world · cumulative" /
    # "incremental conversions (holdout)"
    assert "cumulative" in qini and "incremental conversions (holdout)" in qini


def test_long_subtitles_wrap_instead_of_clipping(tmp_path):
    figures.qini_svg(CURVES, str(tmp_path / "q.svg"), "t",
                     "Simulated world · cumulative incremental conversions (holdout)")
    figures.allocation_svg(ALLOCS, str(tmp_path / "alloc.svg"), "t",
                           "Simulated world · true segments from the generator's hidden rules")
    figures.calibration_svg(CALIBRATION, str(tmp_path / "cal.svg"), "t",
                            "Simulated world · by true segment (holdout, ±SE)")
    for path in sorted(tmp_path.glob("*.svg")):
        root = ET.fromstring(path.read_text())
        height = float(root.get("height"))
        for text in _texts(path.read_text()):
            size = float(text.get("font-size"))
            content = "".join(text.itertext())
            est = 0.62 * size * len(content)
            x = float(text.get("x"))
            anchor = text.get("text-anchor", "start")
            left = x - est / 2 if anchor == "middle" else x
            assert left >= -0.5 and left + est <= 760.5, (path.name, content)
            assert float(text.get("y")) <= height + 0.5


def test_qini_negative_dip_stays_inside_the_plot(tmp_path):
    """The random strategy dips below zero: the y axis must extend below 0
    with a zero line and a scale, instead of letting the curve hang off
    the bottom of the plot (the verifier's render finding)."""
    curves = [("blanket", [(0, 0), (50, -3), (100, -5), (150, -2), (200, 1)]),
              ("uplift", [(0, 0), (50, 12), (100, 24), (150, 30), (200, 33)]),
              ("propensity", [(0, 0), (50, 1), (100, 2), (150, 3), (200, 3)])]
    figures.qini_svg(curves, str(tmp_path / "q.svg"), "t", "subtitle")
    content = (tmp_path / "q.svg").read_text()
    root = ET.fromstring(content)
    ns = "{http://www.w3.org/2000/svg}"
    height = float(root.get("height"))
    deepest = 0.0
    for poly in root.iter(ns + "polyline"):
        for pair in poly.get("points").split():
            x, y = (float(v) for v in pair.split(","))
            assert 0 <= x <= 760 and 0 <= y <= height, "curve outside canvas"
            deepest = max(deepest, y)
    zero_y = {"".join(t.itertext()).strip(): float(t.get("y"))
              for t in _texts(content)}["0"] - 7
    assert deepest > zero_y, "the negative dip must render below the zero line"
