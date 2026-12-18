# REC-5.3 — Jharia Coalfield Mining Subsidence Proposal

**Status:** `PROPOSED` (`PENDING` — Post-Kolkata `PH-08`)  
**Do NOT activate in `configs/cities/` or render on public maps until staged imagery, trough-edge quality gate approval, and independent validation complete.**

## Scientific Methodology Constraints (`REPORT_IMPLEMENTATION_TRACKER.md`)
1. **Processing Strategy:** Use SBAS (`dense_sbas`), **not** PS-InSAR alone, to capture broader mining subsidence bowls and coal-fire affected surfaces.
2. **Quality Gate Variant:** Standard urban steady-ground gate assumptions require a modified **trough-edge gradient tolerance** (`configs/gates/quality_gate.yaml` remains locked for Delhi NCR urban tests).
3. **Literature Sanity Context (`B1`):** Compare spatial mining-trough morphology against Riyas et al. (2021) after full local CPU run completion.
4. **Prerequisites:** Complete Delhi + Kolkata (`PH-08` Steps 1–2), audit ASF `SLC-BURST` track continuity over `86.30..86.48 E, 23.68..23.82 N` (`UTM 45N`), and approve stable bedrock reference pixels outside coal-extraction blocks.
