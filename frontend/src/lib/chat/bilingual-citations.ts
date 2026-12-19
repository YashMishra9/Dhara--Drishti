import type { KnowledgeChunk } from "./knowledge-base";
import type { ChatPageContext } from "./types";

export interface MatchedAreaSummary {
  id: string;
  name: string;
  subtitle: string;
  kind: string;
  valid_px: number;
  median_vel_mmyr: number | null;
  peak_neg_mmyr: number | null;
  median_std_mmyr: number | null;
}

export function detectHindiQuery(
  rawQuery: string,
  pageContext?: ChatPageContext,
): boolean {
  if (pageContext?.language === "hi") return true;
  if (/[\u0900-\u097F]/.test(rawQuery)) return true;
  return /\b(?:in hindi|hindi)\b/i.test(rawQuery);
}

function fmtSigned(val: number | null | undefined, digits = 2): string {
  if (val === null || val === undefined || !Number.isFinite(val)) {
    return "unavailable";
  }
  return `${val > 0 ? "+" : ""}${val.toFixed(digits)}`;
}

export function buildComparisonSummary(
  matches: MatchedAreaSummary[],
  isHindi: boolean,
): string | null {
  if (matches.length < 2) return null;
  const [a, b] = matches;
  const delta =
    a.median_vel_mmyr !== null && b.median_vel_mmyr !== null
      ? a.median_vel_mmyr - b.median_vel_mmyr
      : null;

  if (isHindi) {
    return [
      `**तुलना: ${a.name} बनाम ${b.name}**`,
      `- **${a.name}:** माध्यिका LOS \`${fmtSigned(a.median_vel_mmyr)} mm/yr\`, न्यूनतम/चरम \`${fmtSigned(a.peak_neg_mmyr)} mm/yr\`, 1σ \`±${(a.median_std_mmyr ?? 0).toFixed(2)} mm/yr\` (${a.valid_px.toLocaleString("en-US")} मान्य पिक्सल)`,
      `- **${b.name}:** माध्यिका LOS \`${fmtSigned(b.median_vel_mmyr)} mm/yr\`, न्यूनतम/चरम \`${fmtSigned(b.peak_neg_mmyr)} mm/yr\`, 1σ \`±${(b.median_std_mmyr ?? 0).toFixed(2)} mm/yr\` (${b.valid_px.toLocaleString("en-US")} मान्य पिक्सल)`,
      delta !== null
        ? `- **माध्यिका अंतर:** \`${fmtSigned(delta)} mm/yr\` (दोनों मान एकल-ट्रैक Pass 27 Ascending LOS दिशा में हैं, सीधे ऊर्ध्वाधर नहीं)।`
        : null,
    ]
      .filter(Boolean)
      .join("\n");
  }

  return [
    `**Side-by-Side Comparison: ${a.name} vs ${b.name}**`,
    `- **${a.name}:** median LOS \`${fmtSigned(a.median_vel_mmyr)} mm/yr\`, extreme pixel \`${fmtSigned(a.peak_neg_mmyr)} mm/yr\`, 1σ \`±${(a.median_std_mmyr ?? 0).toFixed(2)} mm/yr\` (${a.valid_px.toLocaleString("en-US")} valid UTM pixels)`,
    `- **${b.name}:** median LOS \`${fmtSigned(b.median_vel_mmyr)} mm/yr\`, extreme pixel \`${fmtSigned(b.peak_neg_mmyr)} mm/yr\`, 1σ \`±${(b.median_std_mmyr ?? 0).toFixed(2)} mm/yr\` (${b.valid_px.toLocaleString("en-US")} valid UTM pixels)`,
    delta !== null
      ? `- **Median difference:** \`${fmtSigned(delta)} mm/yr\` LOS (single-track ascending comparison; not vertical ground truth).`
      : null,
  ]
    .filter(Boolean)
    .join("\n");
}

export function buildReadOnlyWorkflowHelp(
  rawQuery: string,
  isHindi: boolean,
): string | null {
  const q = rawQuery.toLowerCase();
  const asksAction =
    /\b(plot|open|show|export|generate|brief|time\s*series|timeseries|layer|download|report)\b/i.test(
      q,
    ) || /(रिपोर्ट|डाउनलोड|चार्ट|लेयर|ब्रीफ|समय)/.test(rawQuery);
  if (!asksAction) return null;

  const isReportOnly =
    /(report|brief|pdf|csv|रिपोर्ट|ब्रीफ|डाउनलोड)/i.test(rawQuery) &&
    !/(layer|plot|time\s*series|timeseries|लेयर|चार्ट)/i.test(rawQuery);
  if (isReportOnly) return null; // Existing download/report handlers cover direct report queries cleanly.

  if (isHindi) {
    return [
      `**मैप लेयर, समय-श्रृंखला और चयनित-क्षेत्र ब्रीफ (Read-Only गाइड):**`,
      `- मैं सहायक के रूप में लेयर या प्रोसेसिंग जॉब स्वतः नहीं बदल सकता, लेकिन आप \`/deformation\` पर सीधे यह कर सकते हैं:`,
      `1. **समय-श्रृंखला (61-तिथि):** किसी इलाके या हॉटस्पॉट पर क्लिक करें और **History** टैब खोलें।`,
      `2. **लेयर खोलें:** **Layers** दराज से *1σ Uncertainty*, *Temporal Coherence*, या *Quality Mask* चालू करें।`,
      `3. **चयनित क्षेत्र ब्रीफ डाउनलोड:** **Measure** में बिंदु या बहुभुज (polygon) चुनकर **Brief** बटन से स्व-निहित HTML रिपोर्ट (या CSV/GeoJSON/JSON) सेव करें।`,
    ].join("\n");
  }

  return [
    `**Map Layers, Time Series & Selection Briefs (Read-Only Guide):**`,
    `As a read-only assistant I cannot modify active layers or trigger jobs, but on \`/deformation\` you can inspect any supported feature directly:`,
    `- **Plot 61-Epoch Time Series:** Select an indexed locality or cluster (or click near a block) and open **History** to inspect 2021–2022 cumulative LOS displacement.`,
    `- **Switch Layers:** Open the map layer selector to toggle *1σ Uncertainty*, *Temporal Coherence (≥0.70)*, *Quality Mask*, *Hotspots*, or *District/Ward* boundaries.`,
    `- **Download Selection Brief:** In **Measure**, sample any Point or Polygon and click **Brief** (alongside **CSV**, **GeoJSON**, and **JSON**) to export a self-contained selection report.`,
  ].join("\n");
}

export function buildHindiReply(
  rawQuery: string,
  pageContext: ChatPageContext | undefined,
  matchedLocalities: MatchedAreaSummary[],
  specificExp: string | null,
): string {
  if (
    pageContext?.selectedArea &&
    /(चुने|चयनित|selected|इस क्षेत्र|ये बिंदु|point|polygon)/i.test(rawQuery)
  ) {
    const a = pageContext.selectedArea;
    if (a.validPixels === 0 || a.kind === "empty_nodata") {
      return `**चयनित क्षेत्र — ${a.name}:**\n- यहाँ **0 मान्य पिक्सल** हैं क्योंकि Coherence \`0.70\` से कम होने से इसे मास्क्ड रखा गया है; हम खाली जगह पर अनुमानित (शून्य/कृत्रिम) मान नहीं दिखाते।`;
    }
    return [
      `**चयनित क्षेत्र — ${a.name}:**`,
      `- **LOS गति:** माध्यिका \`${fmtSigned(a.medianVelocityMmYr)} mm/yr\`, माध्य \`${fmtSigned(a.velocityMmYr)} mm/yr\` (${a.validPixels?.toLocaleString("en-US") ?? "—"} मान्य पिक्सल)`,
      `- **अनिश्चितता एवं समय-श्रृंखला:** 1σ \`±${a.uncertaintyMmYr?.toFixed(2) ?? "—"} mm/yr\`, संचयी बदलाव \`${fmtSigned(a.cumulativeDispMm, 1)} mm\` (${a.measurementPeriod ?? "2021-01-03..2022-12-24"})`,
      `- **सावधानी:** धनात्मक मान उपग्रह की ओर और ऋणात्मक मान दूर (LOS) गति दर्शाते हैं; यह सीधे ऊर्ध्वाधर धंसाव नहीं है और शहर का स्थिर शोर स्तर \`±3.824 mm/yr\` है।`,
    ].join("\n");
  }

  if (
    matchedLocalities.length >= 2 &&
    /(compare|तुलना|अंतर|vs)/i.test(rawQuery)
  ) {
    const cmp = buildComparisonSummary(matchedLocalities, true);
    if (cmp) return cmp;
  }

  if (matchedLocalities.length > 0) {
    return matchedLocalities
      .slice(0, 2)
      .map((loc) =>
        [
          `**${loc.name}** (*${loc.subtitle}* — सत्यापित 2021–2022 B0 परिणाम):`,
          `- **माध्यिका LOS वेग:** \`${fmtSigned(loc.median_vel_mmyr)} mm/yr\` (${loc.valid_px.toLocaleString("en-US")} मान्य UTM पिक्सल, 1σ अनिश्चितता \`±${(loc.median_std_mmyr ?? 0).toFixed(2)} mm/yr\`)`,
          loc.peak_neg_mmyr !== null
            ? `- **सबसे तेज ऋणात्मक/चरम पिक्सल:** \`${fmtSigned(loc.peak_neg_mmyr)} mm/yr\` (LOS)`
            : null,
          `- **व्याख्या:** ऋणात्मक मान Pass 27 Ascending रडार बीम से दूर की गति दिखाते हैं (सीधे ऊर्ध्वाधर धंसाव नहीं); स्थिर-क्षेत्र शोर स्तर \`±3.824 mm/yr\` है।`,
        ]
          .filter(Boolean)
          .join("\n"),
      )
      .join("\n\n");
  }

  if (specificExp) {
    return `**प्रयोग विवरण (अंग्रेज़ी मेट्रिक्स सहित):**\n${specificExp}\n\n- **नोट:** लॉक्ड \`DEC-12\` गेट में **0/9** D3 प्रयोग पास हुए हैं; \`B0\` ही एकमात्र स्वीकृत बेसलाइन है।`;
  }

  if (/(क्या है|dhara|परिचय|who|what is)/i.test(rawQuery)) {
    return [
      `**धरा-दृष्टि (Dhara-Drishti · EYICPS#50) क्या है?**`,
      `यह भारतीय शहरों में भूमि धंसाव (Land Subsidence) और सैटेलाइट प्रोसेसिंग की **कम्प्यूटेशनल लागत बनाम गुणवत्ता** मापने वाला CPU-प्रथम अनुसंधान प्लेटफ़ॉर्म है (GPU अनिवार्य नहीं)।`,
      `- **सत्यापित दिल्ली NCR बेसलाइन (\`B0\`):** \`61\` Sentinel-1 तिथियाँ (\`2021-01-03\` से \`2022-12-24\`), \`230\` SBAS जोड़े, \`934,462\` मान्य पिक्सल (\`38.71 m\` ग्रिड), और \`7h 41.6m\` कोल्ड CPU समय (\`4.64 GB\` RAM)।`,
      `- **ईमानदार तुलना:** कोई भी रियल-टाइम अलर्ट या अपुष्ट AI जोखिम स्कोर नहीं दिखाया जाता; सभी 9 D3 शॉर्टकट प्रयोग गुणवत्ता गेट में \`FAIL\` रहे हैं।`,
    ].join("\n");
  }

  if (/(विफल|fail|d3|प्रयोग|ऑप्टिमाइजेशन|30\.3)/i.test(rawQuery)) {
    return [
      `**ऑप्टिमाइजेशन प्रयोग (D3-001..009) क्यों विफल हुए?**`,
      `- लॉक्ड \`DEC-12\` गेट की शर्तें (\`>=85%\` पिक्सल कवरेज, \`RMSE <= 6.69 mm/yr\`, \`hotspot F1 >= 0.85\`) कोई भी D3 सेटिंग पूरी नहीं कर सकी (**0/9 पास**)।`,
      `- **30.3× संदर्भ:** \`tophu ICU\` की \`30.3×\` गति केवल **1 जोड़े** (pair) के टेस्ट पर थी; पूरे \`230\` जोड़ों (\`D3-009\`) पर कवरेज \`34.02%\` और \`F1 = 0.151\` तक गिरने से यह **FAIL** हुआ।`,
    ].join("\n");
  }

  if (/(सटीक|grade|अनिश्चितता|शोर|coherence|gnss|वैलिडेशन)/i.test(rawQuery)) {
    return [
      `**माप की सटीकता और सीमाएँ (Grade B बहु-प्रॉक्सी सत्यापन):**`,
      `- **स्थिर-क्षेत्र शोर स्तर (\`sigma_stable\`):** \`±3.824 mm/yr\` (लगभग \`4 mm/yr\` से छोटी गति को बैकग्राउंड शोर माना जाता है; \`42.5%\` शहर इसी दायरे में है)।`,
      `- **स्वतंत्र क्रॉस-जाँच (\`B2\`):** COMET-LiCSAR \`027A\` (\`526\` ब्लॉक) के साथ \`r = 0.9748\` और \`RMSE = 2.551 mm/yr\` तथा साहित्य (` +
        `*Garg et al. 2022*` +
        `) से \`PASS\`, पर 2021–2022 में **कोई समकालीन GNSS स्टेशन (DELH 2023 के बाद) उपलब्ध नहीं** था।`,
    ].join("\n");
  }

  if (
    /(दिल्ली|delhi|क्या मिला|परिणाम|धंस|हॉटस्पॉट)/i.test(rawQuery) &&
    !/(रिपोर्ट|डाउनलोड|download|brief|ब्रीफ|geotiff|csv)/i.test(rawQuery)
  ) {
    return [
      `**सत्यापित दिल्ली NCR 61-तिथि परिणाम (\`2021-01-03\` से \`2022-12-24\`):**`,
      `- **शहर-स्तरीय वितरण:** \`934,462\` मान्य पिक्सल (\`38.71 m\` ग्रिड, \`24.32%\` क्षेत्र) में से \`42.5%\` शांत शोर सीमा (\`±3.824 mm/yr\`) के अंदर हैं।`,
      `- **सबसे तेज ऋणात्मक समूह (\`24\` क्लस्टर):** **\`NEG-01\` (Kapashera–Bijwasan)** में \`1,895\` पिक्सल (\`2.84 km²\`), माध्यिका \`-35.5 mm/yr\`, और चरम \`-83.92 mm/yr\` है (ग्रिड का अधिकतम \`-87.26 mm/yr\` **\`NEG-02\`** में है)।`,
      `- **धनात्मक समूह (\`25\` क्लस्टर):** **\`POS-01\` Dwarka** में \`+14.28 mm/yr\` (UTM माध्यिका) देखा गया। यह एकल-ट्रैक \`LOS\` गति है, शुद्ध ऊर्ध्वाधर धंसाव नहीं।`,
    ].join("\n");
  }

  if (/(los|ऊर्ध्वाधर|vertical|नक्श|map|पढ़ें|रंग)/i.test(rawQuery)) {
    return [
      `**नक्शा और LOS गति कैसे पढ़ें?**`,
      `- **LOS (Line-of-Sight) वेग:** Sentinel-1 Track 27 Ascending रडार किरण की दिशा में माप। **लाल/नारंगी (ऋणात्मक)** = उपग्रह से दूर, **नीला (धनात्मक)** = उपग्रह की ओर, **हल्का धूसर (\`±3.82 mm/yr\`)** = शोर सीमा के अंदर।`,
      `- **Kapashera (\`NEG-01\`)** में सबसे बड़ा समूह (\`1,895\` पिक्सल, माध्यिका \`-35.5 mm/yr\`, चरम \`-83.92 mm/yr\`) और **\`POS-01\` Dwarka** में \`+14.28 mm/yr\` देखा गया — दोनों एकल-कोण LOS हैं, शुद्ध ऊर्ध्वाधर नहीं।`,
    ].join("\n");
  }

  if (/(रिपोर्ट|डाउनलोड|download|brief|ब्रीफ|geotiff|csv)/i.test(rawQuery)) {
    return [
      `**दिल्ली NCR रिपोर्ट व डेटा कहाँ से डाउनलोड करें?**`,
      `- **Data Catalogue (\`/data\`):** 2-पृष्ठ **Regional PDF Brief** (\`/downloads/dhara_drishti_delhi_ncr_brief.pdf\`), 3 metadata-संपन्न CSV, YAML कॉन्फ़िग और GitHub Release \`ph04-b0-delhi-v1\` के चारों \`EPSG:32643\` GeoTIFF।`,
      `- **चयनित क्षेत्र ब्रीफ (\`/deformation\`):** Measure टूल में कोई भी बिंदु या बहुभुज चुनकर **Brief** बटन से तुरंत HTML रिपोर्ट डाउनलोड करें।`,
    ].join("\n");
  }

  if (
    /(kolkata|ahmedabad|mumbai|jharia|sikkim|कोलकाता|अहमदाबाद|शहर)/i.test(
      rawQuery,
    )
  ) {
    return [
      `**शहर कवरेज स्थिति:**`,
      `- वर्तमान में केवल **दिल्ली NCR** (\`61\` तिथियाँ, \`B0\`) में पूर्ण वेग और समय-श्रृंखला मानचित्र उपलब्ध है।`,
      `- **कोलकाता (\`B2\` 94 जोड़े LiCSAR जाँच)** और **अहमदाबाद (3-तिथि स्क्रीनिंग, \`AMD-REF-01\`)** सत्यापित प्रोटोटाइप जांचें हैं — पूर्ण 58/61-तिथि \`B0\` प्रोसेसिंग बैंडविड्थ सीमा के कारण स्थगित है। अन्य शहरों के कोई काल्पनिक डेटा नहीं दिखाए जाते।`,
    ].join("\n");
  }

  return [
    `मैं **"${rawQuery.trim()}"** को किसी विशिष्ट सत्यापित स्थान या प्रयोग से सीधे नहीं जोड़ सका।`,
    `- आप **दिल्ली NCR**, **Kapashera (NEG-01)**, **Dwarka (POS-01)**, **D3-001..009**, **LOS गति**, **सटीकता (Grade B)**, या **रिपोर्ट डाउनलोड** के बारे में पूछ सकते हैं।`,
  ].join("\n");
}

export function appendNumericalCitation(
  reply: string,
  pageContext: ChatPageContext | undefined,
  chunks: readonly KnowledgeChunk[],
  isHindi: boolean,
): string {
  // Only append citation metadata when reply actually states quantitative figures
  const hasMeasurementNumber =
    /\d+(?:\.\d+)?[`\s]*(?:mm\/yr|mm|%|km²|GB|px|pixels|epochs|dates|pairs|×|पिक्सल|तिथियाँ|तिथि|जोड़े)/i.test(
      reply,
    );
  if (!hasMeasurementNumber || reply.includes("Citation (Dataset")) {
    return reply;
  }

  const aggregation = pageContext?.selectedArea
    ? `Selected ${pageContext.selectedArea.kind} (${pageContext.selectedArea.validPixels?.toLocaleString("en-US") ?? "indexed"} masked px)`
    : reply.includes("526")
      ? "500 m comparison blocks (B2 COMET-LiCSAR)"
      : reply.includes("NEG-01") ||
          reply.includes("POS-01") ||
          reply.includes("clusters")
        ? "Connected 38.71 m pixel clusters (min 25 px, |v| > 11.47 mm/yr)"
        : "Delhi NCR 38.71 m masked UTM grid (934,462 px)";

  const srcTitle = pageContext?.selectedArea
    ? "delhi_ncr_localities.json"
    : /D3-|gate/i.test(reply)
      ? "ph07_gate_verdict_snapshot.json"
      : "delhi_b0_raster_meta.json · delhi_b0_timeseries.json";
  const line = isHindi
    ? `\n\n_स्रोत (Citation): \`${srcTitle}\` · अवधि: \`2021-01-03..2022-12-24\` (\`61\` Sentinel-1 तिथियाँ) · स्तर: ${aggregation}_`
    : `\n\n_Citation (Dataset · Dates · Aggregation): \`${srcTitle}\` · \`2021-01-03..2022-12-24\` (\`61\` dates) · ${aggregation}_`;
  return reply + line;
}
