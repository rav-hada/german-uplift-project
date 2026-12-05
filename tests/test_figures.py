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
