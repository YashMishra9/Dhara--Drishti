# PH-08 execution handover

**Confirmed (`DEC-20`, 2026-12-11).** Sohan's laptop lacks physical storage for PH-08. Yash (`WS-B`) explicitly accepted the `PR #41` handover (`DEC-20` updated across `DECISION_LOG`, `TEAM_AND_TASKS`, `DOC04`, and `PROJECT_STATUS`).

| Owner after acceptance | Scope |
| --- | --- |
| Yash (WS-B) | Own PH-08 execution through M8 closure. Finalize both city acquisition plans and obtain approvals for windows, exact footprints and stable references. Verify host storage and processing capacity. Stage missing inputs, verify DEM/orbits/calibration, and archive checksummed acquisition manifests and provenance. Capture the outstanding MOD-02 live authenticated ASF transfer/SAFE assembly split on an approved fresh acquisition. After M7, run each city B0 and the selected optimized configurations, coordinate evaluation, and archive and sign off M8. |
| Saksham (WS-C) | Own independent scientific evaluation, including reference screening, B1, stable-area noise, available independent checks, DEC-12 gate results and leave-one-city-out transfer analysis. |
| Sohan (WS-A) | Supply existing manifests, configuration notes and implementation context on request. The transfer is limited to PH-08 execution and the named live telemetry capture. |

## Inputs and execution

- [Ahmedabad proposal](../configs/proposals/ahmedabad/) uses track 34 descending, IW3 VV bursts 071821/071822. The 2021–22 candidate has 59 epochs and 17.338 GB of catalog burst payload.
- [Kolkata proposal](../configs/proposals/kolkata/) uses track 12 ascending, IW2 VV bursts 023756/023757. The 2021–22 candidate has 61 epochs and 18.955 GB of catalog burst payload.
- The checked-in city YAMLs cover the broader audit period. Record approval of the exact processing windows and epoch groups before staging. Verify Yash's already prepared ISCE DEM bundles, coverage over the approved burst extents and local cache inventory. Resolve matched POEORB EOFs and applicable AUX_CAL. Budget physical free space for the staged SAFEs, auxiliary data, peak scratch and retained results on the actual host volumes. Catalog bytes exclude those overheads. [Existing DEM receipt](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7598897340) · [Reference candidates](https://github.com/YashMishra9/Dhara--Drishti/pull/37)

Use the existing CPU SAR environment. Set paths for the approved city YAML, local `asf_tops_stack` plan, staging workspace, per-city B0 experiment YAML, output directory and PH-07-selected sweep YAML. The runtime plan should specify `staged_safe_dir` pointing to the staging workspace's `safe/` directory.

```sh
python scripts/prepare_dem.py "$city" --bounds "$west" "$south" "$east" "$north" --list-tiles
python scripts/resolve_asf_orbit.py "$parent_scene_id"
python scripts/stage_asf_inputs.py "$city" "$plan" "$staging"
python scripts/run_pipeline.py "$city" "$baseline" --input-manifest "$plan" --output-dir "$runs" --check-staged
python scripts/run_pipeline.py "$city" "$baseline" --input-manifest "$plan" --output-dir "$runs"
python scripts/register_staged_coreg.py "$city" "$tops_stack" "$warm_manifest"
python scripts/run_sweep.py "$city" "$baseline" "$sweep" --input-manifest "$warm_manifest" --output-dir "$runs" --resume
```

Use the verified warm manifest when the selected levers permit reuse and label cache state in paired reports. Use the staged raw plan for comparisons that require cold processing. Run authenticated staging with the instrumented Python burst2safe path and archive transfer wall time, received payload bytes, separate SAFE assembly time, and provenance. Reuse existing matching files and archive acquisition metadata without committing raw binaries. [DEM preparation and ASF setup](../README.md) · [Delhi manifest example](PH03_ACCEPTANCE.md)

## M8 acceptance

After PH-07 is complete, run B0 and the selected budgeted configurations for both additional cities. Demonstrate config-only onboarding with zero changes under `src/` for adding the city configurations. Archive separate city reports with paired costs, quality metrics, locked-gate outcomes, independent checks and recommendations or failure analysis. Compile the leave-one-city-out transfer matrix and keep per-city results separate. DOC04 requires at least two of the three initial cities evaluated cleanly and targets all three. Record the M8 sign-off against the archived results. [PH-08 criteria](DOC04_IMPLEMENTATION_PLAN.md#ph-08--multi-city-testing)
