import type { Measurement } from "@/components/deformation/spatial";

export interface SelectionPdfProvenance {
  source: string;
  validation?: string;
  cityId?: string;
  run: string;
  period: string[];
  referenceLatLon: number[];
  sampling: string;
  limits: string;
}

function pdfSafe(input: string): string {
  return input
    .replaceAll("—", "-")
    .replaceAll("–", "-")
    .replaceAll("−", "-")
    .replaceAll("±", "+/-")
    .replaceAll("σ", "sigma")
    .replaceAll("²", "^2")
    .replaceAll("·", "|")
    .replaceAll("•", "|")
    .replaceAll("≥", ">=")
    .replaceAll("≤", "<=")
    .replace(/[^\x20-\x7e]/g, "?");
}

function pdfEsc(input: string): string {
  return pdfSafe(input)
    .replaceAll("\\", "\\\\")
    .replaceAll("(", "\\(")
    .replaceAll(")", "\\)");
}

function wrapText(text: string, width = 84): string[] {
  const words = pdfSafe(text).split(/\s+/).filter(Boolean);
  if (!words.length) return [""];
  const lines: string[] = [];
  let current = words[0];
  for (let i = 1; i < words.length; i++) {
    const next = words[i];
    if (current.length + 1 + next.length <= width) {
      current += " " + next;
    } else {
      lines.push(current);
      current = next;
    }
  }
  lines.push(current);
  return lines;
}

function fmtNum(v?: number | null, d = 2): string {
  return v == null || !Number.isFinite(v) ? "Unavailable" : v.toFixed(d);
}

export function buildSelectionBriefPdfBlob(
  rows: Measurement[],
  provenance: SelectionPdfProvenance,
  sigmaStableMmYr: number,
  validationGrade: string,
  pageUrl?: string,
  notes: string[] = [],
): Blob {
  const cur = rows[rows.length - 1];
  const pin = rows.length === 2 ? rows[0] : null;
  const v = cur.velocity;
  const geomDesc =
    cur.geometry.type === "Point"
      ? `${fmtNum(cur.geometry.coordinates[1], 6)} N, ${fmtNum(cur.geometry.coordinates[0], 6)} E`
      : `${fmtNum(cur.areaM2 / 1e6, 4)} km^2 polygon (${fmtNum(cur.perimeterKm)} km ring)`;

  const contentLines: Array<{ bold: boolean; text: string }> = [
    {
      bold: true,
      text: `Dhara-Drishti Selection Brief (${cur.geometry.type})`,
    },
    {
      bold: false,
      text: `Run ID: ${provenance.run} | Observation Period: ${provenance.period[0]} to ${provenance.period[1]}`,
    },
    { bold: false, text: `Geometry: ${geomDesc}` },
    { bold: false, text: `Source: ${provenance.source}` },
    { bold: true, text: "Measured Line-of-Sight (LOS) Summary" },
    {
      bold: false,
      text: `Status & Valid Support: ${cur.status} | ${cur.valid.toLocaleString("en-US")} / ${cur.total?.toLocaleString("en-US") ?? "Unavailable"} centres (${fmtNum(cur.coverage, 1)}% valid)`,
    },
    {
      bold: false,
      text: v
        ? `Mean / Median LOS Rate: ${fmtNum(v.mean)} / ${fmtNum(v.median)} mm/yr (SD ${fmtNum(v.sd)})`
        : "Mean / Median LOS Rate: Unavailable (masked or outside coverage)",
    },
    {
      bold: false,
      text: v
        ? `LOS Range & Percentiles: min ${fmtNum(v.min)} .. max ${fmtNum(v.max)} mm/yr | P05 ${fmtNum(v.p05)} .. P95 ${fmtNum(v.p95)}`
        : "LOS Range & Percentiles: Unavailable",
    },
    {
      bold: false,
      text: `1-sigma Uncertainty & Coherence: ${fmtNum(cur.uncertainty)} mm/yr | tcoh ${fmtNum(cur.coherence, 3)} | Noise floor +/-${sigmaStableMmYr} mm/yr`,
    },
  ];

  if (pin) {
    const delta =
      v && pin.velocity
        ? `${fmtNum(v.mean - pin.velocity.mean)} mm/yr`
        : "Unavailable";
    contentLines.push({
      bold: false,
      text: `Pinned Comparison: ${pin.status} | mean ${fmtNum(pin.velocity?.mean)} mm/yr | Current - Pinned = ${delta}`,
    });
  }

  contentLines.push({ bold: true, text: "Sampling, Caveats & Attribution" });
  for (const l of wrapText(provenance.sampling)) {
    contentLines.push({ bold: false, text: l });
  }
  for (const l of wrapText(provenance.limits)) {
    contentLines.push({ bold: false, text: l });
  }
  contentLines.push({
    bold: false,
    text: `Validation Grade: ${validationGrade} — ${provenance.validation ?? ""}`,
  });
  if (pageUrl) {
    for (const l of wrapText(`Share URL: ${pageUrl}`, 80)) {
      contentLines.push({ bold: false, text: l });
    }
  }
  contentLines.push({
    bold: false,
    text:
      provenance.cityId !== "delhi_ncr"
        ? "Attribution: Copernicus Sentinel-1 (ESA/ASF)"
        : "Attribution: Copernicus Sentinel-1 (ESA/ASF) | geoBoundaries IND ADM2 2021 (ODbL-1.0) | DataMeet Delhi (CC BY-SA 2.5 IN) | CGWB/NWDP.",
  });

  for (const text of notes) contentLines.push({ bold: false, text });
  const pages: string[][] = [[]];
  let y = 752;
  for (const { bold, text } of contentLines) {
    const width = bold ? 68 : 90;
    for (const line of wrapText(text, width)) {
      for (let pos = 0; pos < line.length; pos += width) {
        if (y < 52) {
          pages.push([]);
          y = 752;
        }
        pages[pages.length - 1].push(
          "/" +
            (bold ? "F2 12" : "F1 9.5") +
            " Tf 1 0 0 1 48 " +
            y +
            " Tm (" +
            pdfEsc(line.slice(pos, pos + width)) +
            ") Tj",
        );
        y -= bold ? 17 : 13;
      }
    }
  }
  const kids = pages.map((_, i) => 5 + i * 2 + " 0 R").join(" ");
  const objs = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [" + kids + "] /Count " + pages.length + " >>",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Courier >>",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Courier-Bold >>",
  ];
  pages.forEach((lines, i) => {
    const stream = [
      "BT",
      ...lines,
      "/F1 9 Tf 1 0 0 1 48 28 Tm (Dhara-Drishti   " +
        (i + 1) +
        " / " +
        pages.length +
        ") Tj",
      "ET",
    ].join("\n");
    objs.push(
      "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents " +
        (6 + i * 2) +
        " 0 R /Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>",
      "<< /Length " + stream.length + " >>\nstream\n" + stream + "\nendstream",
    );
  });
  const chunks = ["%PDF-1.4\n%DHARA\n"];
  const offsets: number[] = [0];
  let byteLen = chunks[0].length;
  for (let i = 0; i < objs.length; i++) {
    offsets.push(byteLen);
    const body = `${i + 1} 0 obj\n${objs[i]}\nendobj\n`;
    chunks.push(body);
    byteLen += body.length;
  }
  const xrefOffset = byteLen;
  chunks.push(`xref\n0 ${objs.length + 1}\n0000000000 65535 f \n`);
  for (let i = 1; i <= objs.length; i++) {
    chunks.push(`${String(offsets[i]).padStart(10, "0")} 00000 n \n`);
  }
  chunks.push(
    `trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n${xrefOffset}\n%%EOF\n`,
  );

  return new Blob([chunks.join("")], { type: "application/pdf" });
}
