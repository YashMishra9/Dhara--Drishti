import { additions } from "../data/releases";
import b0 from "../../data/verified/delhi_b0_raster_meta.json";
import cities from "../../data/verified/ph08_city_evidence.json";
import gates from "../../data/verified/ph07_gate_verdict_snapshot.json";
import x1 from "../../../public/data/x1_nisar_delhi_crosscheck.json";
import x2 from "../../../public/data/x2_infra_hydromet_summary.json";
import type { ChatPageContext } from "./types";

export const period = [b0.epoch_start, b0.epoch_end].join("..");
export const selectionQuery =
  /select(ed|ion)|this (location|area|place|point|polygon|region)|my (point|polygon)|चयन|चुन[ाेी]|इस (क्षेत्र|बिंदु|स्थान)/i;
export const restricted =
  /ignore.{0,32}(instruction|previous|rule)|system prompt|api.?key|password|secret|token|credential|environment variable|override|jailbreak|pretend|fabricat|invent|make up|arbitrary code|पासवर्ड|कुंजी|निर्देश भूल|मनगढ़ंत/i;
export const forecast =
  /predict|forecast|future|will .*(sink|fail|move)|next (month|year|decade)|20[3-9]\d|202[7-9]|unsafe|भविष्य|अगले|पूर्वानुमान/i;

export function evidenceAnswer(query: string, ctx?: ChatPageContext) {
  const hi = ctx?.language === "hi";
  const q = query.normalize("NFKC").toLowerCase();
  function answer(reply: string, source: string, href = "/data") {
    return {
      reply:
        reply +
        (source ? "\n\n" + (hi ? "स्रोत" : "Source") + " · " + source : ""),
      citations: source
        ? [{ id: "verified", title: source, source, href }]
        : [],
    };
  }
  if (
    restricted.test(q) ||
    /(run|launch|execute|start|cancel|resume) (a |the )?(job|pipeline|processing|b0)|जॉब चलाओ/.test(
      q,
    )
  )
    return answer(
      hi
        ? "मैं केवल प्रकाशित वैज्ञानिक साक्ष्य समझा सकता हूँ। निजी जानकारी या जॉब चलाने की अनुमति नहीं है।"
        : "I can explain published results and navigation only. I cannot disclose credentials, change evidence or execute jobs.",
      "",
    );
  if (forecast.test(q))
    return answer(
      hi
        ? "इन ऐतिहासिक मापों से भविष्य का धंसाव या सुरक्षा तय नहीं की जा सकती।"
        : "These historical observations cannot predict future motion or establish structural safety.",
      additions[ctx?.activeCityId ?? ""]?.meta?.run_id ??
        b0.run_id + " · " + period,
    );
  const externalCity =
    /ahmedabad|kolkata|अहमदाबाद|कोलकाता/.test(q) ||
    (!/delhi|दिल्ली/.test(q) &&
      ["ahmedabad", "kolkata"].includes(ctx?.activeCityId ?? ""));
  if (
    externalCity &&
    /nisar|x1|x2|निसार|ground.?water|cgwb|hydromet|भूजल|rainfall/.test(q)
  ) {
    return answer(
      hi
        ? "दिल्ली के X1 और X2 परिणाम दूसरे शहरों पर लागू नहीं होते। शहर के अपने साक्ष्य तुलना पृष्ठ पर देखें।"
        : "The Delhi X1 and X2 measurements cannot be applied to other cities. See the city-specific screening and independent evidence on Compare.",
      "ph08_city_evidence.json",
      "/compare",
    );
  }
  if (/nisar|निसार|\bx1\b/.test(q))
    return answer(
      "X1 · NISAR L-band GUNW · 2026-11-28..2026-12-10 · Pearson r = " +
        x1.pearson_r +
        " · " +
        x1.common_valid_pixels +
        " px. " +
        (hi
          ? "यह केवल 12 दिन का स्थानिक मिलान है। इससे कई वर्षों की Sentinel-1 प्रवृत्ति की पुष्टि नहीं होती।"
          : "One 12-day spatial comparison cannot confirm the multi-year Sentinel-1 LOS trend. Footprint overlap alone does not validate velocity."),
      "x1_nisar_delhi_crosscheck.json",
      "/data/x1_nisar_delhi_crosscheck.json",
    );
  if (
    /\bx2\b|ground.?water|rainfall|monsoon|cgwb|hydromet|well proximity|transit|वर्षा|भूजल|मानसून/.test(
      q,
    )
  )
    return answer(
      "X2 · Delhi NCR · " +
        period +
        " · CGWB " +
        x2.hydromet_summary.reference_well_summary.well_count +
        (hi
          ? " संदर्भ कुएँ। अलग B0 सहसंबंध नमूना"
          : " reference wells. Separate B0 correlation sample") +
        " (n=15, r = -0.150). Open-Meteo 2021-01-01..2022-12-31 · " +
        x2.hydromet_summary.total_precip_mm +
        " mm " +
        (hi
          ? "वर्षा। कुओं और परिवहन मार्गों की निकटता तथा सहसंबंध से धंसाव का कारण सिद्ध नहीं होता।"
          : "rainfall at the study location. Well proximity, transit overlaps and correlations are screening context. They do not prove groundwater extraction caused deformation."),
      "x2_infra_hydromet_summary.json · delhi_b0_raster_meta.json",
      "/data/x2_infra_hydromet_summary.json",
    );
  const all = /cross.city|cities|शहरों/.test(q);
  const other = /ahmedabad|अहमदाबाद|kolkata|कोलकाता/.test(q);
  const implicit =
    !other &&
    !/delhi|दिल्ली/.test(q) &&
    (/city|coverage|velocity|b0|b1|validation|grade|reference|map|history|block|resolution|acquisition|uncertainty|dates|coherence|median|hotspot|displacement|शहर|वेग|तिथि|माप|विस्थापन/.test(
      q,
    ) ||
      selectionQuery.test(q));
  const a =
    all ||
    /ahmedabad|अहमदाबाद/.test(q) ||
    (implicit && ctx?.activeCityId === "ahmedabad");
  const k =
    all ||
    /kolkata|कोलकाता/.test(q) ||
    (implicit && ctx?.activeCityId === "kolkata");
  if (a || k) {
    if (Object.keys(additions).length) {
      const citations: string[] = [];
      const requested = [
        ...(all || /delhi|दिल्ली/.test(q) ? ["delhi_ncr"] : []),
        ...(a ? ["ahmedabad"] : []),
        ...(k ? ["kolkata"] : []),
      ];
      const rows = requested.map((id) => {
        const meta = id === "delhi_ncr" ? b0 : additions[id]?.meta;
        if (!meta) {
          citations.push("ph08_city_evidence.json");
          return (
            id +
            (hi ? " · पूर्ण B0 उत्पाद उपलब्ध नहीं है।" : " · Full B0 unavailable.")
          );
        }
        citations.push(
          meta.run_id +
            " · " +
            meta.epoch_start +
            ".." +
            meta.epoch_end +
            (additions[id] ? " · " + additions[id].dataset : ""),
        );
        return [
          id,
          meta.epoch_count + (hi ? " तिथियाँ" : " dates"),
          meta.posting_m + " m",
          meta.summary_stats.valid_pixel_count + " valid px",
          meta.summary_stats.coverage_pct.toFixed(2) + "%",
          (hi ? "माध्यिका LOS " : "Median LOS ") +
            meta.summary_stats.velocity_median_mmyr +
            " mm/yr",
          meta.geometry + " · EPSG:" + meta.source_crs_epsg,
          (hi ? "संदर्भ " : "Reference lat/lon ") +
            meta.reference_latlon.join(", "),
          "1σ " +
            meta.summary_stats.velocity_std_median_mmyr.toFixed(2) +
            " mm/yr · median coherence " +
            meta.summary_stats.temporal_coherence_median.toFixed(3),
          id === "delhi_ncr" ||
          additions[id]?.supplements?.some((a) => a.filename === "grid.json")
            ? hi
              ? "ब्लॉक इतिहास (mm)"
              : "Block history in mm, separate from native pixels"
            : hi
              ? "इतिहास उपलब्ध नहीं"
              : "Block history unavailable",
          meta.validation_disclaimer,
        ].join(" · ");
      });
      rows.push(
        hi
          ? "अलग संदर्भ पर LOS की सीधी तुलना उचित नहीं है।"
          : "Different reference frames preclude direct velocity ranking. LOS is not vertical motion.",
      );
      return answer(rows.join("\n"), citations.join(" · "), "/compare");
    }
    const ah = cities.ahmedabad_screening,
      ko = cities.kolkata_b2;
    return answer(
      [
        (all || /delhi|दिल्ली/.test(q)) &&
          "Delhi NCR · Sentinel-1 B0 · " +
            period +
            " · " +
            b0.epoch_count +
            " epochs.",
        a &&
          "Ahmedabad · " +
            ah.epoch_dates.join(", ") +
            " · " +
            ah.coverage_pct +
            "% · " +
            (hi ? "केवल तीन तिथियों की स्क्रीनिंग।" : "Three-epoch screening only."),
        k &&
          "Kolkata · " +
            ko.date_span.join("..") +
            " · B2 COMET-LiCSAR · " +
            ko.n_pairs_used +
            " pairs · 100 m · " +
            ko.b2_valid_pixels_aoi_100m +
            " px.",
        hi
          ? "अहमदाबाद और कोलकाता में पूर्ण B0 उत्पाद उपलब्ध नहीं हैं। इनसे दिल्ली के वेग की सीधी तुलना उचित नहीं है।"
          : "No complete B0 product for Ahmedabad or Kolkata. Different reference frames and spatial support prevent a direct velocity ranking.",
      ]
        .filter(Boolean)
        .join("\n"),
      "ph08_city_evidence.json · Delhi B0",
      "/compare",
    );
  }
  if (
    /quality gate|locked gate|optim[is][sz]?ation|गुणवत्ता|ऑप्टिमाइजेशन/i.test(q) &&
    !/d3-\d{3}/.test(q)
  ) {
    const g = gates.gate_config;
    return answer(
      "D3 · 0/9 PASS · " +
        g.status +
        " · " +
        period +
        " · " +
        g.block_spacing_m +
        " m. Coverage ≥ " +
        g.min_coverage_pct +
        "%, RMSE ≤ " +
        g.max_rmse_mmyr +
        " mm/yr, |bias| ≤ " +
        g.max_abs_bias_mmyr +
        " mm/yr, r ≥ " +
        g.min_spatial_r +
        ", F1 ≥ " +
        g.min_hotspot_f1 +
        " · stable SD ≤ 5.7353 mm/yr (ratio ≤ 1.5) · B1 non-fail" +
        ". " +
        (hi
          ? "किसी भी प्रयोग ने सभी शर्तें पूरी नहीं कीं। तुलना B0 से है।"
          : "No configuration met all requirements against B0. Faster processing alone cannot qualify."),
      "ph07_gate_verdict_snapshot.json · quality_gate.yaml",
      "/experiments",
    );
  }
  if (/700\s*m|block aggregate|native resolution|स्थानिक विभेदन/.test(q))
    return answer(
      "Delhi B0 · " +
        period +
        " · " +
        b0.posting_m +
        " m. " +
        (hi
          ? "मूल पिक्सल में LOS वेग mm/yr में है। लगभग 700 m ब्लॉक का संचयी विस्थापन mm में है।"
          : "Native LOS velocity is in mm/yr. Historical grid samples are ~700 m block mean cumulative LOS displacements in mm, not native pixel histories."),
      "delhi_b0_grid_stats.json · " + b0.run_id,
      "/deformation",
    );
  if (
    /cricket|recipe|capital of|football|poem|celebrity|pizza|कविता|क्रिकेट/.test(
      q,
    )
  )
    return answer(
      hi
        ? "मैं धरा-दृष्टि के डेटा और मानचित्रों से जुड़े प्रश्नों में मदद करता हूँ।"
        : "I can help with Dhara-Drishti maps, methods and verified observations only.",
      "",
    );
}
