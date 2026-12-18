"""Selection-specific report generator backed strictly by verified /area-analysis outputs."""

from __future__ import annotations

import csv
import html
import io
import json
from typing import Any


def _fmt(val: float | int | None, digits: int = 2) -> str:
    if val is None:
        return "Unavailable"
    if isinstance(val, int):
        return f"{val:,}"
    return f"{val:.{digits}f}"


def render_report_csv(report: dict[str, Any]) -> str:
    """Emit UTF-8 LF CSV with metadata header lines matching Phase 3 export style."""
    buf = io.StringIO()
    prov = report["provenance"]
    summary = report["summary"]
    buf.write("# Dhara-Drishti Area Analysis Export\n")
    buf.write(f"# City: {report['city_id']} | Run ID: {prov['run_id']}\n")
    buf.write(
        f"# Measurement Period: {prov['period'][0]} to {prov['period'][1]} "
        f"| Viewing Geometry: {prov['geometry']}\n"
    )
    buf.write(f"# Spatial Support: {summary['spatial_support']}\n")
    buf.write(f"# Caveat: {prov['limits']}\n")
    writer = csv.writer(buf, lineterminator="\n")
    vel = summary.get("velocity") or {}
    writer.writerow(
        [
            "city_id",
            "title",
            "status",
            "spatial_support",
            "area_km2",
            "valid_px",
            "total_centres",
            "coverage_pct",
            "mean_los_mmyr",
            "median_los_mmyr",
            "sd_mmyr",
            "min_mmyr",
            "max_mmyr",
            "p05_mmyr",
            "p10_mmyr",
            "p90_mmyr",
            "p95_mmyr",
            "median_sigma_mmyr",
            "median_tcoh",
            "geometry_json",
        ]
    )
    writer.writerow(
        [
            report["city_id"],
            report["title"],
            summary["status"],
            summary["spatial_support"],
            round(float(summary.get("area_m2", 0.0)) / 1e6, 6),
            summary.get("valid", 0),
            summary.get("total", ""),
            round(float(summary["coverage"]), 3) if summary.get("coverage") is not None else "",
            vel.get("mean", ""),
            vel.get("median", ""),
            vel.get("sd", ""),
            vel.get("min", ""),
            vel.get("max", ""),
            vel.get("p05", ""),
            vel.get("p10", ""),
            vel.get("p90", ""),
            vel.get("p95", ""),
            summary.get("uncertainty", ""),
            summary.get("coherence", ""),
            json.dumps(summary.get("geometry")) if summary.get("geometry") else "",
        ]
    )
    return buf.getvalue()


def render_report_markdown(report: dict[str, Any], language: str = "en") -> str:
    """Render concise verifiable Markdown brief in English or Hindi."""
    s = report["summary"]
    vel = s.get("velocity") or {}
    prov = report["provenance"]
    ts = report.get("timeseries")

    if language == "hi":
        lines = [
            f"# धरा-दृष्टि क्षेत्र विश्लेषण रिपोर्ट — {report['title']}",
            "",
            f"- **शहर / Run ID:** `{report['city_id']}` / `{prov['run_id']}`",
            f"- **मापन अवधि:** `{prov['period'][0]}` से `{prov['period'][1]}` ({prov['epoch_count']} Sentinel-1 तिथियाँ)",
            f"- **स्थिति व कवरेज:** `{s['status']}` — {_fmt(s.get('valid', 0))} मान्य / {_fmt(s.get('total'))} केंद्र ({_fmt(s.get('coverage'), 1)}% मान्य), समर्थन `{s['spatial_support']}`",
            f"- **माध्य / माध्यिका LOS वेग:** `{_fmt(vel.get('mean'))}` / `{_fmt(vel.get('median'))}` mm/yr (रेंज `{_fmt(vel.get('min'))}` से `{_fmt(vel.get('max'))}` mm/yr)",
            f"- **अनिश्चितता (1σ) व सिग्नल सुसंगतता (Coherence):** σ = `{_fmt(s.get('uncertainty'))}` mm/yr | Coherence = `{_fmt(s.get('coherence'), 3)}` | शोर-स्तर (Noise Floor) `±{prov['sigma_stable_mmyr']}` mm/yr",
        ]
        if ts:
            end_val = ts["series_mean_mm"][-1] if ts.get("series_mean_mm") else None
            lines.append(
                f"- **61-तिथि संचयी समय-श्रृंखला:** `{ts.get('label', report['title'])}` — अंतिम संचयी LOS विस्थापन `{_fmt(end_val, 1)}` mm ({ts.get('trend_class', 'measured')})"
            )
        lines.extend(
            [
                "",
                "## वैज्ञानिक सीमाएँ एवं लाइसेंस (Mandatory Caveats)",
                f"- **LOS ज्यामिति:** {prov['limits_hi']}",
                f"- **सत्यापन श्रेणी:** {prov['validation_note']}",
                f"- **स्रोत व लाइसेंस:** {', '.join(report['licenses'])}",
            ]
        )
        return "\n".join(lines) + "\n"

    lines = [
        f"# Dhara-Drishti Area Brief — {report['title']}",
        "",
        f"- **City / Run ID:** `{report['city_id']}` / `{prov['run_id']}`",
        f"- **Observation Window:** `{prov['period'][0]}` to `{prov['period'][1]}` ({prov['epoch_count']} Sentinel-1 dates)",
        f"- **Status & Valid Support:** `{s['status']}` — {_fmt(s.get('valid', 0))} valid / {_fmt(s.get('total'))} centres ({_fmt(s.get('coverage'), 1)}% valid), support `{s['spatial_support']}`",
        f"- **LOS Velocity (Mean / Median):** `{_fmt(vel.get('mean'))}` / `{_fmt(vel.get('median'))}` mm/yr (range `{_fmt(vel.get('min'))}` to `{_fmt(vel.get('max'))}` mm/yr, SD `{_fmt(vel.get('sd'))}`)",
        f"- **1σ Uncertainty & Temporal Coherence:** σ = `{_fmt(s.get('uncertainty'))}` mm/yr | coherence = `{_fmt(s.get('coherence'), 3)}` | stable noise floor `±{prov['sigma_stable_mmyr']}` mm/yr",
    ]
    if ts:
        end_val = ts["series_mean_mm"][-1] if ts.get("series_mean_mm") else None
        lines.append(
            f"- **61-Epoch Cumulative Trajectory:** `{ts.get('label', report['title'])}` — end cumulative LOS displacement `{_fmt(end_val, 1)}` mm ({ts.get('trend_class', 'measured')})"
        )
    lines.extend(
        [
            "",
            "## Scientific Caveats & Licensing",
            f"- **Geometry & Error Floor:** {prov['limits']}",
            f"- **Validation Status:** {prov['validation_note']}",
            f"- **Data Attribution:** {', '.join(report['licenses'])}",
        ]
    )
    return "\n".join(lines) + "\n"


def render_report_html(report: dict[str, Any], language: str = "en") -> str:
    """Self-contained printable HTML selection brief (supports Print-to-PDF cleanly)."""
    s = report["summary"]
    vel = s.get("velocity") or {}
    prov = report["provenance"]
    ts = report.get("timeseries")
    title = html.escape(str(report["title"]))
    heading = (
        f"धरा-दृष्टि क्षेत्र रिपोर्ट — {title}"
        if language == "hi"
        else f"Dhara-Drishti Area Brief — {title}"
    )
    caveat_text = html.escape(prov["limits_hi"] if language == "hi" else prov["limits"])
    ts_row = ""
    if ts and ts.get("series_mean_mm"):
        ts_row = (
            f"<tr><th>61-Epoch End Shift</th><td>{_fmt(ts['series_mean_mm'][-1], 1)} mm "
            f"({html.escape(str(ts.get('trend_class', 'measured')))})</td></tr>"
        )
    licenses = "".join(f"<li>{html.escape(item)}</li>" for item in report["licenses"])
    return (
        "<!doctype html><html lang="
        + ('"hi"' if language == "hi" else '"en"')
        + "><head><meta charset='utf-8'/><title>"
        + title
        + "</title><style>body{font-family:system-ui,sans-serif;max-width:780px;margin:28px auto;padding:0 16px;color:#111;line-height:1.5}"
        "table{width:100%;border-collapse:collapse;margin:16px 0}th,td{border:1px solid #d4d4d8;padding:8px 10px;text-align:left;font-size:14px}"
        "th{background:#f4f4f5;width:36%}.warn{background:#fffbeb;border:1px solid #d97706;padding:12px 14px;border-radius:6px;margin-top:18px;font-size:13px}"
        "code{background:#f4f4f5;padding:1px 5px;border-radius:4px}</style></head><body>"
        f"<h1>{heading}</h1>"
        f"<p><strong>Run:</strong> <code>{html.escape(prov['run_id'])}</code> &middot; "
        f"<strong>Period:</strong> {html.escape(prov['period'][0])} to {html.escape(prov['period'][1])} &middot; "
        f"<strong>Support:</strong> <code>{html.escape(s['spatial_support'])}</code></p>"
        "<table>"
        f"<tr><th>Status</th><td>{html.escape(s['status'])}</td></tr>"
        f"<tr><th>Valid Support</th><td>{_fmt(s.get('valid', 0))} / {_fmt(s.get('total'))} centres ({_fmt(s.get('coverage'), 1)}% valid)</td></tr>"
        f"<tr><th>Area</th><td>{_fmt((s.get('area_m2') or 0.0) / 1e6, 4)} km&sup2;</td></tr>"
        f"<tr><th>Mean / Median LOS Velocity</th><td>{_fmt(vel.get('mean'))} / {_fmt(vel.get('median'))} mm/yr</td></tr>"
        f"<tr><th>LOS Range (Min .. Max) / SD</th><td>{_fmt(vel.get('min'))} .. {_fmt(vel.get('max'))} mm/yr (SD {_fmt(vel.get('sd'))})</td></tr>"
        f"<tr><th>Uncertainty (1&sigma;) / Coherence</th><td>{_fmt(s.get('uncertainty'))} mm/yr &middot; {_fmt(s.get('coherence'), 3)}</td></tr>"
        f"{ts_row}"
        "</table>"
        f"<div class='warn'><strong>Mandatory Caveats:</strong> {caveat_text}<br/>"
        f"<strong>Validation:</strong> {html.escape(prov['validation_note'])}</div>"
        f"<h2>Attribution &amp; Reproducibility</h2><ul>{licenses}</ul>"
        "</body></html>"
    )
