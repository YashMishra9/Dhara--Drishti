# MOD-01 and MOD-02 minimum viable acceptance

Both modules meet their DOC03 minimum viable implementation scope.

| Criterion | Evidence |
| --- | --- |
| MOD-01 city and pipeline validation | YAML/JSON loaders and immutable configs validate WGS84 AOI, UTM EPSG, orbit and direction, dates, reference bounds, supported B0 parameters and single-track LOS. Tests cover malformed input, duplicate keys, bounds, conflicting flags and physical parameter ranges. [Config tests](../tests/test_config.py) |
| MOD-01 hashing and integration | Canonical SHA-256 captures processing settings and manifest overrides. Validated configs flow into the runner. Sweep settings validate the supported parameter grids. The [DEC-12 gate](../configs/gates/quality_gate.yaml) is locked after B0. MOD-08 owns and tests numerical evaluation-gate validation. [Evaluation test](../tests/test_ph07_sweep_eval.py) |
| MOD-02 instrumentation and errors | JSONL events carry run/config identity. Hardware and version snapshots, child-process CPU/RSS samples, wall time and storage tiers are written to atomic telemetry. Tests cover unreadable process samples, telemetry I/O failures, download and repackaging separation, and checksum-verified warm/cold provenance. [Telemetry tests](../tests/test_telemetry.py) |
| MOD-02 full Delhi B0 cost record | PR #35 contains the five-session ledger labelled cold for processing, with pre-staged raw inputs. It records 27,697.361 s compute, 4.642648 GB peak RSS, 18.734024 GB raw staged, 86.876967 GB peak scratch and 10.063171 GB retained. Download time and bytes are zero within this B0 processing record. Cloud cost is zero. [Consolidated ledger](evidence/ph04/telemetry_consolidated_summary.json) |
| MOD-02 CPU accounting | Per-stage telemetry records sampled CPU seconds. The exporter and consolidator now expose sampled compute CPU-hours from compute and repackaging stages, excluding nested detail and transfer. The total is unknown if a required stage sample is absent. The archived B0 summary and CSV omit CPU values. WS-A requested Yash's original non-overlapping stage samples. [Evidence request](https://github.com/YashMishra9/Dhara--Drishti/issues/1#issuecomment-7618376652) |

PR #21 demonstrates real three-epoch cold processing and checksum-verified warm coregistration. PR #23 verifies transfer and SAFE assembly separation with a loopback replay of real PH-02 files. The legacy full-pilot staging receipt reports combined timing and unknown network bytes. WS-A will capture the separate live authenticated ASF trace during the next approved fresh acquisition.

Full-scope work remains conditional. WS-A and WS-B will agree on backend-specific sweep parameters when selected. WS-A will account for external HyP3/CDSE credits or VM rates if those services are used. Neither activity gates minimum viable closure.
