"""Selection-specific report generator backed strictly by verified /area-analysis outputs."""

from __future__ import annotations

import csv
import html
import io
import json
import re
import textwrap
from typing import Any


def _fmt(val: float | int | None, digits: int = 2) -> str:
    if val is None:
        return "Unavailable"
    if isinstance(val, int):
        return f"{val:,}"
    return f"{val:.{digits}f}"


def _area(summary):
    return summary["area_m2"] / 1e6 if summary.get("area_m2") is not None else None


def _details(report):
    prov, s = report["provenance"], report["summary"]
    geom = s.get("geometry")
    selection = s.get("area_id") or json.dumps(geom, separators=(",", ":"))
    lines = [
        f"{report['city_id']} | {prov['dataset']} | {prov['method']}",
        f"{prov['geometry_crs']} | Raster {prov['raster_crs']} at {prov['posting_m']} m",
        f"Reference lat/lon {prov['reference_latlon']} | {prov['sampling']}",
        f"Selection {selection}",
    ]
    if (s.get("velocity") or {}).get("median") is None:
        lines.append("No valid LOS estimate for this support. Missing observations are not zero.")
    ts = report.get("timeseries")
    if ts:
        lines.append(
            f"History support: {ts['label']} | {ts.get('source', 'delhi_b0_timeseries.json')}"
        )
    return [*lines, *prov["context"]]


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
    buf.write(f"# Validation: {prov['validation_note']}\n")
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
            "run_id",
            "dataset",
            "start",
            "end",
            "geometry_crs",
            "raster_crs",
            "context",
            "history_support",
            "history_mm",
            "history_dates",
        ]
    )
    writer.writerow(
        [
            report["city_id"],
            report["title"],
            summary["status"],
            summary["spatial_support"],
            _area(summary),
            summary.get("valid", 0),
            summary.get("total", ""),
            summary.get("coverage"),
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
            prov["run_id"],
            prov["dataset"],
            *prov["period"],
            prov["geometry_crs"],
            prov["raster_crs"],
            " ".join(prov["context"]),
            (report.get("timeseries") or {}).get("label"),
            json.dumps((report.get("timeseries") or {}).get("series_mean_mm", [])),
            json.dumps((report.get("timeseries") or {}).get("dates", [])),
        ]
    )
    return buf.getvalue()


def render_report_markdown(report: dict[str, Any], language: str = "en") -> str:
    """Render concise verifiable Markdown brief in English or Hindi."""
    safe_title = re.sub(r"([\\`*_{\[\]()#!|])", r"\\\1", html.escape(report["title"]))
    s = report["summary"]
    vel = s.get("velocity") or {}
    prov = report["provenance"]
    ts = report.get("timeseries")

    if language == "hi":
        lines = [
            f"# धरा-दृष्टि क्षेत्र विश्लेषण रिपोर्ट — {safe_title}",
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
                f"- **{len(ts['dates'])}-तिथि संचयी समय-श्रृंखला:** `{ts.get('label', report['title'])}` — अंतिम संचयी LOS विस्थापन `{_fmt(end_val, 1)}` mm ({ts.get('trend_class', 'measured')})"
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
        return "\n".join([*lines, "", *_details(report)]) + "\n"

    lines = [
        f"# Dhara-Drishti Area Brief — {safe_title}",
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
            f"- **{len(ts['dates'])}-Epoch Cumulative Trajectory:** `{ts.get('label', report['title'])}` — end cumulative LOS displacement `{_fmt(end_val, 1)}` mm ({ts.get('trend_class', 'measured')})"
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
    return "\n".join([*lines, "", *_details(report)]) + "\n"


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

    def label(en, hi):
        return hi if language == "hi" else en

    ts_row = ""
    if ts and ts.get("series_mean_mm"):
        ts_row = (
            f"<tr><th>{label('Cumulative LOS displacement', 'संचयी LOS विस्थापन')}</th><td>{html.escape(ts['label'])} · {_fmt(ts['series_mean_mm'][-1], 1)} mm "
            f"({html.escape(str(ts.get('trend_class', 'measured')))})</td></tr>"
        )
    licenses = "".join(f"<li>{html.escape(item)}</li>" for item in report["licenses"])
    return (
        "<!doctype html><html lang="
        + ('"hi"' if language == "hi" else '"en"')
        + "><head><meta charset='utf-8'/><title>"
        + title
        + "</title><style>body{overflow-wrap:anywhere;font-family:system-ui,sans-serif;max-width:780px;margin:28px auto;padding:0 16px;color:#111;line-height:1.5}"
        "table{width:100%;border-collapse:collapse;margin:16px 0}th,td{border:1px solid #d4d4d8;padding:8px 10px;text-align:left;font-size:14px}"
        "th{background:#f4f4f5;width:36%}.warn{background:#fffbeb;border:1px solid #d97706;padding:12px 14px;border-radius:6px;margin-top:18px;font-size:13px}"
        "code{background:#f4f4f5;padding:1px 5px;border-radius:4px}</style></head><body>"
        f"<h1>{heading}</h1>"
        f"<p><strong>Run:</strong> <code>{html.escape(prov['run_id'])}</code> &middot; "
        f"<strong>Period:</strong> {html.escape(prov['period'][0])} to {html.escape(prov['period'][1])} &middot; "
        f"<strong>Support:</strong> <code>{html.escape(s['spatial_support'])}</code></p>"
        "<table>"
        f"<tr><th>{label('Status', 'स्थिति')}</th><td>{html.escape(s['status'])}</td></tr>"
        f"<tr><th>{label('Valid Support', 'मान्य अवलोकन')}</th><td>{_fmt(s.get('valid', 0))} / {_fmt(s.get('total'))} centres ({_fmt(s.get('coverage'), 1)}% valid)</td></tr>"
        f"<tr><th>{label('Area', 'क्षेत्रफल')}</th><td>{_fmt(_area(s), 4)} km&sup2;</td></tr>"
        f"<tr><th>{label('Mean / Median LOS Velocity', 'माध्य / माध्यिका LOS वेग')}</th><td>{_fmt(vel.get('mean'))} / {_fmt(vel.get('median'))} mm/yr</td></tr>"
        f"<tr><th>{label('LOS Range (Min .. Max) / SD', 'LOS सीमा / मानक विचलन')}</th><td>{_fmt(vel.get('min'))} .. {_fmt(vel.get('max'))} mm/yr (SD {_fmt(vel.get('sd'))})</td></tr>"
        f"<tr><th>{label('Uncertainty (1&sigma;) / Coherence', 'अनिश्चितता (1σ) / सुसंगतता')}</th><td>{_fmt(s.get('uncertainty'))} mm/yr &middot; {_fmt(s.get('coherence'), 3)}</td></tr>"
        f"{ts_row}"
        "</table>"
        f"<div class='warn'><strong>Mandatory Caveats:</strong> {caveat_text}<br/>"
        f"<strong>Validation:</strong> {html.escape(prov['validation_note'])}</div>"
        f"<h2>Attribution &amp; Reproducibility</h2><ul>{licenses}</ul>"
        + "".join(
            f'<p style="overflow-wrap:anywhere">{html.escape(line)}</p>'
            for line in _details(report)
        )
        + "</body></html>"
    )


def _pdf_safe(text: str) -> str:
    """Normalize text for standard PDF Type1 WinAnsi fonts without failing on glyphs."""
    replacements = {
        "—": "-",
        "–": "-",
        "±": "+/-",
        "σ": "sigma",
        "²": "^2",
        "·": "|",
        "…": "...",
    }
    out = text
    for src, dst in replacements.items():
        out = out.replace(src, dst)
    return out.encode("ascii", "replace").decode("ascii")


def _pdf_escape(text: str) -> str:
    clean = _pdf_safe(text)
    return clean.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _wrap_lines(text: str, width: int = 86) -> list[str]:
    words = _pdf_safe(text).split()
    if not words:
        return [""]
    lines: list[str] = []
    cur = words[0]
    for w in words[1:]:
        if len(cur) + 1 + len(w) <= width:
            cur += " " + w
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    return lines


def render_report_pdf(report: dict[str, Any], language: str = "en") -> bytes:
    """Generate a deterministic dependency-free PDF 1.4 selection brief."""
    s = report["summary"]
    vel = s.get("velocity") or {}
    prov = report["provenance"]
    ts = report.get("timeseries")

    rows: list[tuple[bool, str]] = [
        (True, f"Dhara-Drishti Area Brief - {report['title']}"),
        (
            False,
            f"City: {report['city_id']} | Run ID: {prov['run_id']} | Support: {s['spatial_support']}",
        ),
        (
            False,
            f"Observation Window: {prov['period'][0]} to {prov['period'][1]} ({prov['epoch_count']} Sentinel-1 dates)",
        ),
        (False, f"Viewing Geometry: {prov['geometry']}"),
    ]
    if language == "hi":
        rows.append(
            (
                False,
                "Hindi Summary Note: Built-in Type1 PDF renders verified values in ASCII/English; download HTML/Markdown for Devanagari script.",
            )
        )
    rows.extend(
        [
            (True, "Measured Statistics (LOS Only)"),
            (
                False,
                f"Status & Valid Support: {s['status']} | {_fmt(s.get('valid', 0))} valid / {_fmt(s.get('total'))} centres ({_fmt(s.get('coverage'), 1)}% valid)",
            ),
            (False, f"Selection Area: {_fmt(_area(s), 4)} km^2"),
            (
                False,
                f"Mean / Median LOS Velocity: {_fmt(vel.get('mean'))} / {_fmt(vel.get('median'))} mm/yr",
            ),
            (
                False,
                f"LOS Range (Min..Max) & SD: {_fmt(vel.get('min'))} .. {_fmt(vel.get('max'))} mm/yr (SD {_fmt(vel.get('sd'))})",
            ),
            (
                False,
                f"1-sigma Uncertainty & Coherence: {_fmt(s.get('uncertainty'))} mm/yr | tcoh {_fmt(s.get('coherence'), 3)} | Noise floor +/-{prov['sigma_stable_mmyr']} mm/yr",
            ),
        ]
    )
    if ts and ts.get("series_mean_mm"):
        rows.append(
            (
                False,
                f"{len(ts['dates'])}-Epoch Cumulative Trajectory ({ts.get('label', report['title'])}): end shift {_fmt(ts['series_mean_mm'][-1], 1)} mm ({ts.get('trend_class', 'measured')})",
            )
        )

    rows.append((True, "Scientific Caveats & Attribution"))
    for line in _wrap_lines(prov["limits"], width=86):
        rows.append((False, line))
    for line in _wrap_lines(f"Validation: {prov['validation_note']}", width=86):
        rows.append((False, line))
    for lic in report.get("licenses", [])[:5]:
        for line in _wrap_lines(f"- {lic}", width=84):
            rows.append((False, line))

    rows.extend((False, line) for line in _details(report))
    pages: list[list[str]] = [[]]
    y = 752
    for bold, text in rows:
        # Fixed-width text gives even long unbroken geometry a known right margin.
        for line in textwrap.wrap(_pdf_safe(text), width=68 if bold else 90):
            if y < 52:
                pages.append([])
                y = 752
            font = "F2" if bold else "F1"
            size = 12 if bold else 9.5
            pages[-1].append(f"/{font} {size} Tf 1 0 0 1 48 {y} Tm ({_pdf_escape(line)}) Tj")
            y -= 17 if bold else 13

    kids = " ".join(f"{5 + 2 * i} 0 R" for i in range(len(pages)))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold >>",
    ]
    for i, page in enumerate(pages):
        page.append(f"/F1 9 Tf 1 0 0 1 48 28 Tm (Dhara-Drishti   {i + 1} / {len(pages)}) Tj")
        stream = "\n".join(["BT", *page, "ET"]).encode("ascii")
        objects.extend(
            [
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {6 + 2 * i} 0 R /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>".encode(),
                f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream",
            ]
        )
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = [0]
    for idx, obj in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(f"{idx} 0 obj\n".encode("latin-1") + obj + b"\nendobj\n")
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("latin-1"))
    out.extend(
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return bytes(out)
