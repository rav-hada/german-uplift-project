"""The committed artifacts cannot drift: fresh runs must reproduce them,
and the README must carry the analysis's numbers. verify_report.py is the
gate; the pipeline entrypoint must run on the committed CSV."""
import os
import subprocess
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_verify_report_passes():
    result = subprocess.run(
        [sys.executable, os.path.join(REPO, "scripts", "verify_report.py")],
        capture_output=True, text=True, timeout=600)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.startswith("PASS:")


def test_pipeline_entrypoint_runs_on_committed_csv():
    result = subprocess.run(
        [sys.executable, os.path.join(REPO, "scripts", "uplift_analysis.py"),
         "--csv", os.path.join(REPO, "data", "german_retail_data.csv")],
        capture_output=True, text=True, timeout=600)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "calibration" in result.stdout
    assert "who should get the coupon" in result.stdout
