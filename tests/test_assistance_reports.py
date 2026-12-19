"""Archived products only. Native parity also runs against the ARM64 staging image."""

import csv
import hashlib
import io
import json
from pathlib import Path

import pytest

from dhara_drishti.api import ApiDataError, DharaDataService

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "frontend/public/data"
POINT = {"type": "Point", "coordinates": [77.07316832, 28.52309929]}
REGION = {
    "type": "Polygon",
    "coordinates": [[[77.061, 28.515], [77.081, 28.526], [77.064, 28.53], [77.061, 28.515]]],
}


def test_context_sources():
    for name in ("x1_nisar_delhi_crosscheck.json", "x2_infra_hydromet_summary.json"):
        original = ROOT / "docs/evidence/ph09" / name
        assert original.read_text(encoding="utf-8") == (PUBLIC / name).read_text(encoding="utf-8")
    for artifact in json.loads(original.read_bytes())["artifacts"].values():
        data = (ROOT / artifact["path"]).read_bytes().replace(b"\r\n", b"\n")
        # The original Open-Meteo JSON was archived on Windows. Git stores it with LF.
        if artifact["path"].endswith("hydromet.json"):
            assert (
                hashlib.sha256(data).hexdigest()
                == "24a0550cfa41fc98f7b476616f5e74f0c8e8f5ded357cada5129e91887edfbc6"
            )
            data = data.replace(b"\n", b"\r\n")
        assert len(data) == artifact["bytes"]
        assert hashlib.sha256(data).hexdigest() == artifact["sha256"]


def test_locality_identity_and_missing_denominators():
    s = DharaDataService()
    for unsupported in ["kolkata", "ahmedabad"]:
        with pytest.raises(ApiDataError):
            s.build_area_report(city_id=unsupported, area_id="NEG-01")
    with pytest.raises(ApiDataError):
        s.build_area_report(area_id="NEG-01", geometry_payload=POINT)
    with pytest.raises(ApiDataError):
        s.build_area_report(area_id="NEG-01", title="  =SUM(1)")
    row = s.build_area_report(area_id="NEG-01")[1]
    assert row["summary"]["total"] is None and row["summary"]["area_m2"] is None
    assert len(row["timeseries"]["dates"]) == 61


@pytest.mark.parametrize("fmt", ["html", "markdown", "csv", "pdf"])
def test_formats(fmt):
    s = DharaDataService()
    data = s.build_area_report(
        area_id="NEG-01", title="<script>alert(1)</script>", report_format=fmt, language="hi"
    )[1]
    if fmt == "pdf":
        assert b"X1 NISAR" in data and b"X2 CGWB" in data
        assert b"Hindi Summary Note" in data
    elif fmt == "csv":
        row = next(csv.DictReader(line for line in io.StringIO(data) if not line.startswith("#")))
        assert row["total_centres"] == row["coverage_pct"] == row["area_km2"] == ""
        assert len(json.loads(row["history_mm"])) == 61
    else:
        assert "माध्य" in data
        assert "धरा-दृष्टि" in data and "<script>" not in data
        assert "X1 NISAR" in data and "X2 CGWB" in data and "EPSG:32643" in data


def test_full_pdf_pagination():
    data = DharaDataService().build_area_report(
        area_id="NEG-01", title="A" * 4100, report_format="pdf"
    )[1]
    assert data.count(b"/Type /Page ") >= 2 and b"x2_infra_hydromet_summary.json" in data


def test_selection_support():
    service = DharaDataService()
    for geometry in [POINT, REGION]:
        actual = service.analyze_area(geometry)
        report = service.build_area_report(geometry_payload=geometry)[1]
        assert report["summary"] == actual
        assert report["provenance"]["run_id"] == actual["run_id"]
        assert report["provenance"]["assets"]
        if actual["spatial_support"] == "native_38_7m_pixels":
            if geometry == POINT:
                assert actual["velocity"]["mean"] == -83.9215087890625
                assert "700 m" in report["timeseries"]["label"]
                assert (
                    report["timeseries"]["dates"]
                    == json.loads((PUBLIC / "delhi_b0_grid_stats.json").read_bytes())["dates"]
                )
            else:
                assert actual["velocity"]["median"] == -58.73765563964844
                assert actual["velocity"]["histogram"] == [4, 44, 66, 17, 8, 5, 5, 9, 34, 25]
                assert (actual["valid"], actual["total"]) == (217, 969)
                assert actual["coverage"] == pytest.approx(100 * 217 / 969)
                assert actual["uncertainty"] == pytest.approx(1.27594053745)
                assert actual["coherence"] == pytest.approx(0.7385549545)
                assert report["timeseries"] is None


def test_grid_cannot_supply_native_denominators():
    service = DharaDataService()
    service._native_index = None
    result = service.analyze_area(POINT)
    assert result["spatial_support"] == "grid_700m_fallback"
    assert result["valid"] > 0
    assert result["total"] is None and result["coverage"] is None
