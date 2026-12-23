"""Verified Earth-observation repository & area-analysis service engine."""

from __future__ import annotations

import hashlib
import json
import math
import re
import statistics
import struct
from copy import copy
from pathlib import Path
from typing import Any

from .geometry import (
    latlon_to_utm,
    point_in_ring,
    polygon_area_m2,
    polygon_perimeter_km,
    validate_geojson_geometry,
)
from .reports import (
    render_report_csv,
    render_report_html,
    render_report_markdown,
    render_report_pdf,
)
from .storage import (
    AreaCacheBackend,
    SpatialAuditBackend,
    build_area_cache_key,
    resolve_optional_backends_from_env,
)

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[3]


class ApiNotFoundError(LookupError):
    """Raised when a requested city, area, or record is missing."""


class ApiDataError(ValueError):
    """Raised when a requested measurement or operation is unsupported by verified data."""


def _quantile_linear(sorted_vals: list[float], p: float) -> float:
    pos = (len(sorted_vals) - 1) * p
    lo = math.floor(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _build_histogram(vals: list[float], bins: int = 12) -> list[int]:
    if not vals:
        return [0] * bins
    lo, hi = min(vals), max(vals)
    if hi == lo:
        return [len(vals)]
    span = hi - lo
    counts = [0] * bins
    for val in vals:
        idx = min(bins - 1, max(0, int((val - lo) / span * bins)))
        counts[idx] += 1
    return counts


class DharaDataService:
    """Single-source-of-truth query and spatial inspection service."""

    def __init__(
        self,
        repo_root: Path | None = None,
        *,
        cache: AreaCacheBackend | None = None,
        audit_store: SpatialAuditBackend | None = None,
    ) -> None:
        self.repo_root = Path(repo_root or DEFAULT_REPO_ROOT).resolve()
        default_cache, default_audit = resolve_optional_backends_from_env()
        self._cache: AreaCacheBackend = cache if cache is not None else default_cache
        self._audit: SpatialAuditBackend = audit_store if audit_store is not None else default_audit
        self.frontend_dir = self.repo_root / "frontend"
        self.verified_dir = self.frontend_dir / "src" / "data" / "verified"
        self.public_data_dir = self.frontend_dir / "public" / "data"
        self.public_api_dir = self.frontend_dir / "public" / "api" / "v1"
        self.downloads_dir = self.frontend_dir / "public" / "downloads"
        self.native_dir = self.frontend_dir / "public" / "native-b0"
        self.evidence_dir = self.repo_root / "docs" / "evidence"

        self._raster_meta = self._load_json(self.verified_dir / "delhi_b0_raster_meta.json")
        self._ph04_summary = self._load_json(self.verified_dir / "ph04_consolidated_summary.json")
        self._experiments_api = self._load_json(self.public_api_dir / "experiments.json")
        self._hotspots = self._load_json(self.public_data_dir / "delhi_b0_hotspots.geojson")
        self._timeseries = self._load_json(self.public_data_dir / "delhi_b0_timeseries.json")
        self._grid_stats = self._load_json(self.public_data_dir / "delhi_b0_grid_stats.json")
        self._localities = self._load_json(self.public_data_dir / "delhi_ncr_localities.json")
        self._licenses = self._load_json(self.public_data_dir / "attribution_licenses.json")

        self._native_index: dict[str, Any] | None = None
        native_idx_path = self.native_dir / "index.json"
        if native_idx_path.is_file():
            raw = native_idx_path.read_bytes()
            if hashlib.sha256(raw).hexdigest() != (
                "c189d6cb6c2c4a0d48248376c1915c99c448b2a6ed3274002b4364539691b28c"
            ):
                raise ApiDataError("Native index checksum mismatch. Run prepare-native.mjs.")
            self._native_index = json.loads(raw)

        self._tile_cache: dict[str, dict[int, tuple[float, float, float]]] = {}

        self._dataset = "ph04-b0-delhi-v1"
        self._support = "native_38_7m_pixels"
        self._releases: dict[str, DharaDataService] = {}
        self._entries = {}
        self._missing_releases = set()
        reviews = self._load_json(self.verified_dir / "release_reviews.json")
        for city, entry in self._load_json(self.verified_dir / "city_releases.json").items():
            if review := reviews.get(entry["dataset"]):
                meta = entry["meta"]
                note = review + " " + meta["validation_disclaimer"]
                entry = {**entry, "meta": {**meta, "validation_disclaimer": note}}
            # A clean CPU checkout may not have built any native tiles yet.
            # Never dispatch a declared, unbuilt product to the pilot view.
            try:
                self._releases[city] = self._release_view(city, entry)
            except FileNotFoundError:
                self._missing_releases.add(city)
            else:
                self._entries[city] = entry

    def _release_view(self, city: str, entry: dict[str, Any]) -> DharaDataService:
        """One fixed view per release, sharing the audit/cache backends only."""
        tag = entry["dataset"]
        m = entry["meta"]
        targets = self._load_json(self.verified_dir / "release_targets.json")
        if (
            city not in targets
            or entry["version"] != 1
            or entry["track"] != targets[city]["relative_orbit"]
            or entry["direction"] != targets[city]["direction"]
            or m["city_id"] != city
            or m["source_crs_epsg"] != targets[city]["utm_epsg"]
            or m["units"] != "mm/yr"
            or not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,79}", tag)
            or city not in tag
        ):
            raise ApiDataError("Invalid city release")
        view = copy(self)
        view._releases = {}
        view._raster_meta = m
        view._dataset = tag
        view._tile_cache = {}
        view._support = "native_pixels"
        view.native_dir = self.native_dir / city / tag

        def verified(name, digest):
            raw = (view.native_dir / name).read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ApiDataError(f"Bad {city} {name} digest")
            return json.loads(raw)

        g = verified("index.json", entry["indexHash"])
        if (
            g["epsg"] != targets[city]["utm_epsg"]
            or g["hashes"] != [a["sha256"] for a in m["release_assets"]]
            or [g["height"], g["width"]] != m["source_shape"]
            or abs(g["step"] - m["posting_m"]) > 0.0001
            or g["valid"] != m["summary_stats"]["valid_pixel_count"]
            or not all(re.fullmatch("[0-9a-f]{64}", d) for d in g["tiles"].values())
        ):
            raise ApiDataError("Release grid mismatch")
        view._native_index = g
        view._localities = []
        view._hotspots = {}
        view._timeseries = {"dates": entry["dates"]}
        view._grid_stats = {"cells": []}
        for a in entry.get("supplements", []):
            if a["filename"] not in ("grid.json", "hotspots.geojson"):
                raise ApiDataError("Unknown supplement")
            data = verified(a["filename"], a["sha256"])
            if data["city_id"] != city or data["run_id"] != m["run_id"]:
                raise ApiDataError("Wrong supplementary release")
            if a["filename"] == "grid.json":
                if data["dates"] != entry["dates"]:
                    raise ApiDataError("Wrong history dates")
                view._grid_stats = data
            else:
                view._hotspots = data
        return view

    @staticmethod
    def _load_json(path: Path) -> Any:
        return json.loads(path.read_text(encoding="utf-8"))

    def _load_native_tile(self, key: str) -> dict[int, tuple[float, float, float]]:
        if key in self._tile_cache:
            return self._tile_cache[key]
        if self._native_index is None:
            return {}
        digest = self._native_index.get("tiles", {}).get(key)
        if not digest:
            self._tile_cache[key] = {}
            return {}
        tile_path = self.native_dir / f"{digest}.bin"
        raw = tile_path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest or len(raw) % 16:
            raise OSError("Native tile integrity failure")
        pixels: dict[int, tuple[float, float, float]] = {}
        for local_idx, vel, unc, coh in struct.iter_unpack("<Ifff", raw):
            pixels[local_idx] = (vel, unc, coh)
        self._tile_cache[key] = pixels
        return pixels

    def _city_records(self) -> dict[str, dict[str, Any]]:
        b2_delhi = self._load_json(
            self.evidence_dir / "ph08" / "b2" / "delhi_027A_licsar_b2_summary.json"
        )
        b2_kolkata = self._load_json(
            self.evidence_dir / "ph08" / "b2" / "kolkata_012A_licsar_b2_summary.json"
        )
        ahmedabad_screen = self._load_json(
            self.evidence_dir / "ph08" / "ahmedabad" / "ahmedabad_3epoch_screening_summary.json"
        )
        records = {
            "delhi_ncr": {
                "city_id": "delhi_ncr",
                "name": "Delhi NCR (Southwest Corridor Pilot)",
                "availability": "released_b0_baseline",
                "full_b0_ready": True,
                "product_type": "LOS relative deformation velocity & 61-epoch displacement stack",
                "observation_window": [
                    self._raster_meta["epoch_start"],
                    self._raster_meta["epoch_end"],
                ],
                "epoch_count": self._raster_meta["epoch_count"],
                "pair_count": 230,
                "track": 27,
                "direction": "ascending",
                "validation_grade": self._raster_meta["validation_grade"],
                "validation_note": (
                    "Grade B multi-proxy (Garg et al. 2022 B1 PASS + COMET-LiCSAR 027A B2 "
                    f"r={b2_delhi['comparison_vs_b0_500m_blocks']['pearson_r']} across "
                    f"{b2_delhi['comparison_vs_b0_500m_blocks']['n_common_blocks']} blocks); "
                    "zero overlapping 2021-2022 GNSS measurements."
                ),
                "geometry": self._raster_meta["geometry"],
                "sigma_stable_mmyr": self._raster_meta["sigma_stable_mmyr"],
                "reference_latlon": self._raster_meta["reference_latlon"],
                "wgs84_bounds": self._raster_meta["wgs84_bounds"],
                "valid_pixel_count": self._raster_meta["summary_stats"]["valid_pixel_count"],
                "coverage_pct": self._raster_meta["summary_stats"]["coverage_pct"],
            },
            "kolkata": {
                "city_id": "kolkata",
                "name": "Kolkata Metropolitan Region",
                "availability": "external_licsar_b2_check_only",
                "full_b0_ready": False,
                "product_type": "External COMET-LiCSAR 012A cross-comparison archived; full 61-epoch local B0 deferred",
                "observation_window": b2_kolkata["date_span"],
                "epoch_count": b2_kolkata["n_epochs_inverted"],
                "pair_count": b2_kolkata["n_pairs_used"],
                "track": 12,
                "direction": "ascending",
                "validation_grade": "Cross-check only (Grade C context)",
                "validation_note": (
                    f"External COMET-LiCSAR frame {b2_kolkata['licsar_frame']} "
                    f"({b2_kolkata['n_pairs_used']} pairs, {b2_kolkata['b2_valid_pixels_aoi_100m']} valid 100m px); "
                    "no validated full local native B0 release."
                ),
                "geometry": "LOS (Track 12 Ascending COMET-LiCSAR external product)",
                "sigma_stable_mmyr": None,
                "reference_latlon": b2_kolkata["reference_point_screened"]["latlon"],
                "wgs84_bounds": b2_kolkata["aoi_bounds"],
                "valid_pixel_count": b2_kolkata["b2_valid_pixels_aoi_100m"],
                "coverage_pct": b2_kolkata["b2_coverage_pct_aoi_100m"],
            },
            "ahmedabad": {
                "city_id": "ahmedabad",
                "name": "Ahmedabad Urban Region",
                "availability": "three_epoch_screening_only",
                "full_b0_ready": False,
                "product_type": "PH-08 3-epoch config-only pipeline & reference screening; full 58-epoch B0 deferred",
                "observation_window": [
                    ahmedabad_screen["epoch_dates"][0],
                    ahmedabad_screen["epoch_dates"][-1],
                ],
                "epoch_count": ahmedabad_screen["epochs"],
                "pair_count": 3,
                "track": 34,
                "direction": "descending",
                "validation_grade": "Screening only (NOT long-term velocity)",
                "validation_note": (
                    f"3-epoch Track 34 IW3 screening only (valid={ahmedabad_screen['valid_pixel_count']:,} px, "
                    f"AMD-REF-01 locked); insufficient span for multi-year velocity."
                ),
                "geometry": "LOS (Track 34 Descending IW3 3-epoch screening)",
                "sigma_stable_mmyr": None,
                "reference_latlon": ahmedabad_screen["reference_candidates_screened"][0][
                    "ref_latlon"
                ],
                "wgs84_bounds": [72.46, 22.91, 72.73, 23.16],
                "valid_pixel_count": ahmedabad_screen["valid_pixel_count"],
                "coverage_pct": ahmedabad_screen["coverage_pct"],
            },
        }

        for city in self._missing_releases:
            records[city].update(availability="release_assets_unavailable", full_b0_ready=False)
        for city, entry in self._entries.items():
            m = entry["meta"]
            files = {a["filename"] for a in entry.get("supplements", [])}
            records[city] = {
                "city_id": city,
                "name": city.title(),
                "run_id": m["run_id"],
                "dataset": entry["dataset"],
                "availability": "released_b0_baseline",
                "full_b0_ready": True,
                "product_type": "Relative LOS velocity",
                "history_available": "grid.json" in files,
                "hotspots_available": "hotspots.geojson" in files,
                "observation_window": [m["epoch_start"], m["epoch_end"]],
                "dates": entry["dates"],
                "validation_note": m["validation_disclaimer"],
                **{k: entry[k] for k in ("track", "direction", "pair_count")},
                **{
                    k: m[k]
                    for k in (
                        "geometry",
                        "epoch_count",
                        "validation_grade",
                        "sigma_stable_mmyr",
                        "reference_latlon",
                        "wgs84_bounds",
                        "source_crs_epsg",
                        "posting_m",
                    )
                },
                **m["summary_stats"],
            }
        return records

    def verify_native(self) -> None:
        """Check release bytes without inflating all sparse records into the query cache."""
        if self._missing_releases:
            raise OSError("Missing registered city assets")
        for view in self._releases.values():
            view.verify_native()
        if self._native_index is None:
            raise OSError("No native index")
        for digest in self._native_index["tiles"].values():
            raw = (self.native_dir / f"{digest}.bin").read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise OSError("Bad native tile")

    def check_ready(self) -> None:
        if self._native_index is None or self._missing_releases:
            raise OSError("Missing native index")
        self._audit.check_ready()

    def get_health(self) -> dict[str, Any]:
        return {
            "status": "ok",
            "api_version": "1.0.0",
            "static_evidence_ready": True,
            "native_tiles_ready": self._native_index is not None,
            "native_valid_pixels": (
                self._native_index["valid"] if self._native_index is not None else None
            ),
            "grid_blocks": len(self._grid_stats.get("cells", [])),
            "cities_indexed": list(self._city_records().keys()),
            "cache_backend": self._cache.backend_name,
            "audit_backend": self._audit.backend_name,
        }

    def list_cities(self) -> dict[str, Any]:
        cities = list(self._city_records().values())
        return {
            "count": len(cities),
            "primary_reference": "delhi_ncr",
            "cities": cities,
        }

    def get_city_summary(self, city_id: str) -> dict[str, Any]:
        records = self._city_records()
        if city_id not in records:
            raise ApiNotFoundError(f"Unknown city_id: {city_id!r}")
        return records[city_id]

    def get_deformation(self, city_id: str = "delhi_ncr") -> dict[str, Any]:
        if city_id in self._releases:
            return self._releases[city_id].get_deformation(city_id)
        summary = self.get_city_summary(city_id)
        if not summary["full_b0_ready"]:
            raise ApiDataError(
                f"Full B0 deformation raster is unavailable for {city_id} "
                f"(current availability: {summary['availability']}). Never substitute zeros for missing data."
            )
        return {
            "city_id": city_id,
            "run_id": self._raster_meta["run_id"],
            "product_type": "LOS velocity & uncertainty raster",
            "dataset": self._dataset,
            "supplements": self._entries.get(city_id, {}).get("supplements", []),
            "config_hash": self._entries.get(city_id, {}).get("config_hash"),
            "manifest_sha256": self._entries.get(city_id, {}).get("manifest_sha256"),
            "geometry": self._raster_meta["geometry"],
            "geometry_caveat": (
                "Positive values indicate motion toward the satellite along Line-of-Sight; "
                "single-track LOS rate is NOT automatically equivalent to vertical subsidence."
            ),
            "units": self._raster_meta["units"],
            "source_crs_epsg": self._raster_meta["source_crs_epsg"],
            "posting_m": self._raster_meta["posting_m"],
            # The verified B0 float rasters use NaN, which is not valid JSON.
            "nodata_value": None,
            "nodata_encoding": "IEEE NaN in float rasters, null in JSON",
            "quality_mask": {"valid": 1, "excluded": 0, "nodata": 255},
            "observation_window": [
                self._raster_meta["epoch_start"],
                self._raster_meta["epoch_end"],
            ],
            "reference_latlon": self._raster_meta["reference_latlon"],
            "sigma_stable_mmyr": self._raster_meta["sigma_stable_mmyr"],
            "validation_grade": self._raster_meta["validation_grade"],
            "validation_note": summary["validation_note"],
            "wgs84_bounds": self._raster_meta["wgs84_bounds"],
            "summary_stats": self._raster_meta["summary_stats"],
            "release_assets": self._raster_meta["release_assets"],
            "native_tiles_ready": self._native_index is not None,
        }

    def get_hotspots(self, city_id: str = "delhi_ncr", sign: str | None = None) -> dict[str, Any]:
        if city_id in self._releases:
            return self._releases[city_id].get_hotspots(city_id, sign)
        summary = self.get_city_summary(city_id)
        if not summary["full_b0_ready"]:
            raise ApiDataError(
                f"Derived B0 hotspot clusters are unavailable for {city_id} "
                f"(current availability: {summary['availability']})."
            )
        if not self._hotspots:
            raise ApiDataError("No archived hotspot polygons for this release.")
        features = list(self._hotspots.get("features", []))
        if sign is not None:
            norm = sign.strip().lower()
            if norm in ("subsidence", "away", "negative", "subsidence_los"):
                features = [f for f in features if f["properties"].get("class") == "subsidence_los"]
            elif norm in ("uplift", "toward", "positive", "uplift_los"):
                features = [f for f in features if f["properties"].get("class") == "uplift_los"]
            else:
                raise ApiDataError(
                    f"Unsupported sign filter {sign!r}; use 'subsidence' or 'uplift'."
                )
        return {
            "type": "FeatureCollection",
            "city_id": city_id,
            "run_id": self._raster_meta["run_id"],
            "hotspot_rule": self._raster_meta["hotspot_rule"],
            "geometry_caveat": "LOS deformation clusters only; not confirmed vertical subsidence.",
            "count": len(features),
            "features": features,
        }

    def get_timeseries(
        self, city_id: str = "delhi_ncr", area_id: str | None = None
    ) -> dict[str, Any]:
        if city_id in self._releases:
            return self._releases[city_id].get_timeseries(city_id, area_id)
        summary = self.get_city_summary(city_id)
        if not summary["full_b0_ready"]:
            raise ApiDataError(
                f"B0 time series is unavailable for {city_id} "
                f"(current availability: {summary['availability']})."
            )
        dates = self._timeseries["dates"]
        if city_id in self._entries:
            grid = self._grid_stats
            if not grid["cells"]:
                raise ApiDataError("No block history for this release.")
            match = re.fullmatch(r"block-(\d{1,8})", area_id or "block-0")
            if not match or int(match[1]) >= len(grid["cells"]):
                raise ApiNotFoundError("Unknown block identifier")
            row = grid["cells"][int(match[1])]
            return {
                "city_id": city_id,
                "run_id": self._raster_meta["run_id"],
                "area_id": match[0],
                "dates": dates,
                "epoch_count": len(dates),
                "units": "mm",
                "center_lon_lat": row[:2],
                "cell_size_approx_m": grid["cell_size_approx_m"],
                "geometry": "relative LOS block mean",
                "series_mean_mm": [
                    None if v is None else round(v * grid["series_scale"], 1) for v in row[12]
                ],
            }
        bperp = self._timeseries["bperp_m"]
        target = (area_id or "NEG-01").strip()

        if target.lower() in ("reference", "reference_point", "loc_ref_pt"):
            entry = dict(self._timeseries["reference_point"])
            entry["id"] = "reference_point"
            entry["label"] = "Reference Control Window"
        elif target in self._timeseries.get("hotspots", {}):
            entry = dict(self._timeseries["hotspots"][target])
        elif target in self._timeseries.get("districts", {}):
            entry = dict(self._timeseries["districts"][target])
        elif target in self._timeseries.get("wards", {}):
            entry = dict(self._timeseries["wards"][target])
        else:
            raise ApiNotFoundError(
                f"No archived 61-epoch series found for area_id={target!r} in {city_id}."
            )

        return {
            "city_id": city_id,
            "run_id": self._raster_meta["run_id"],
            "area_id": entry.get("id", target),
            "label": entry.get("label", target),
            "units": self._timeseries.get("units", "mm"),
            "geometry": self._timeseries.get("geometry"),
            "epoch_count": len(dates),
            "dates": dates,
            "bperp_m": bperp,
            "series_mean_mm": entry.get("series_mean_mm", []),
            "series_p25_mm": entry.get("series_p25_mm", []),
            "series_p75_mm": entry.get("series_p75_mm", []),
            "trend_class": entry.get("trend_class"),
            "slope_2021_mmyr": entry.get("slope_2021_mmyr"),
            "slope_2022_mmyr": entry.get("slope_2022_mmyr"),
            "median_vel_mmyr": entry.get("median_vel_mmyr"),
            "median_std_mmyr": entry.get("median_std_mmyr"),
            "valid_px": entry.get("valid_px"),
        }

    def get_experiments(
        self, scope: str | None = None, gate_verdict: str | None = None
    ) -> dict[str, Any]:
        payload = json.loads(json.dumps(self._experiments_api))
        runs = list(payload.get("runs", []))
        if scope:
            s_low = scope.strip().lower()
            if s_low == "baseline":
                runs = [r for r in runs if str(r.get("experiment_id", "")).upper().startswith("B0")]
            elif s_low in ("d3", "sweep"):
                runs = [r for r in runs if str(r.get("experiment_id", "")).upper().startswith("D3")]
            else:
                runs = [
                    r
                    for r in runs
                    if s_low in str(r.get("experiment_id", "")).lower()
                    or s_low in str(r.get("notes", "")).lower()
                    or s_low in str(r.get("cache_state", "")).lower()
                ]
        if gate_verdict:
            v_up = gate_verdict.strip().upper()
            runs = [r for r in runs if str(r.get("gate_verdict", "")).upper() == v_up]
        payload["runs"] = runs
        payload["filtered_count"] = len(runs)
        return payload

    def _analyze_native(self, geom: dict[str, Any]) -> dict[str, Any]:
        g = self._native_index
        assert g is not None
        x0, y0, step = float(g["x"]), float(g["y"]), float(g["step"])
        width, height, edge = int(g["width"]), int(g["height"]), int(g["edge"])

        if geom["type"] == "Point":
            lon, lat = geom["coordinates"]
            ex, ny = latlon_to_utm(lat, lon, self._raster_meta["source_crs_epsg"])
            px = (ex - x0) / step
            py = (y0 - ny) / step
            ix, iy = math.floor(px), math.floor(py)
            if ix < 0 or iy < 0 or ix >= width or iy >= height:
                return {
                    "status": "outside_coverage",
                    "spatial_support": self._support,
                    "geometry": geom,
                    "area_m2": 0.0,
                    "perimeter_km": 0.0,
                    "valid": 0,
                    "total": 1,
                    "inside": 0,
                    "coverage": 0.0,
                    "velocity": None,
                    "uncertainty": None,
                    "coherence": None,
                }
            u, v = ix // edge, iy // edge
            tile = self._load_native_tile(f"{u}-{v}")
            local_idx = (iy - v * edge) * edge + (ix - u * edge)
            sample = tile.get(local_idx)
            if sample is None:
                return {
                    "status": "masked_out",
                    "spatial_support": self._support,
                    "geometry": geom,
                    "area_m2": 0.0,
                    "perimeter_km": 0.0,
                    "valid": 0,
                    "total": 1,
                    "inside": 1,
                    "coverage": 0.0,
                    "velocity": None,
                    "uncertainty": None,
                    "coherence": None,
                }
            vel, unc, coh = sample
            return {
                "status": "measured",
                "spatial_support": self._support,
                "geometry": geom,
                "area_m2": 0.0,
                "perimeter_km": 0.0,
                "valid": 1,
                "total": 1,
                "inside": 1,
                "coverage": 100.0,
                "velocity": {
                    "mean": vel,
                    "median": vel,
                    "sd": 0.0,
                    "min": vel,
                    "max": vel,
                    "p05": vel,
                    "p10": vel,
                    "p90": vel,
                    "p95": vel,
                    "histogram": [1],
                },
                "uncertainty": unc if math.isfinite(unc) else None,
                "coherence": coh if math.isfinite(coh) else None,
            }

        rings_ll = geom["coordinates"]
        area_m2 = polygon_area_m2(rings_ll)
        perim_km = polygon_perimeter_km(rings_ll[0])
        rings_px: list[list[tuple[float, float]]] = []
        min_x, max_x = math.inf, -math.inf
        min_y, max_y = math.inf, -math.inf
        for ring in rings_ll:
            px_ring: list[tuple[float, float]] = []
            for lon, lat in ring:
                ex, ny = latlon_to_utm(lat, lon, self._raster_meta["source_crs_epsg"])
                px = (ex - x0) / step
                py = (y0 - ny) / step
                px_ring.append((px, py))
                min_x, max_x = min(min_x, px), max(max_x, px)
                min_y, max_y = min(min_y, py), max(max_y, py)
            rings_px.append(px_ring)

        x_lo = math.ceil(min_x - 0.5)
        x_hi = math.floor(max_x - 0.5)
        y_lo = math.ceil(min_y - 0.5)
        y_hi = math.floor(max_y - 0.5)
        cells = max(0, x_hi - x_lo + 1) * max(0, y_hi - y_lo + 1)
        if cells * sum(map(len, rings_px)) > 25_000_000:
            raise ApiDataError("Region too expensive. Simplify or split the polygon.")
        outer = rings_px[0]
        holes = rings_px[1:]

        total = 0
        in_raster_total = 0
        vel_vals: list[float] = []
        unc_vals: list[float] = []
        coh_vals: list[float] = []

        for iy in range(y_lo, y_hi + 1):
            cy = iy + 0.5
            for ix in range(x_lo, x_hi + 1):
                cx = ix + 0.5
                if not point_in_ring(cx, cy, outer):
                    continue
                if any(point_in_ring(cx, cy, hole) for hole in holes):
                    continue
                total += 1
                if ix < 0 or iy < 0 or ix >= width or iy >= height:
                    continue
                in_raster_total += 1
                u, v = ix // edge, iy // edge
                tile = self._load_native_tile(f"{u}-{v}")
                sample = tile.get((iy - v * edge) * edge + (ix - u * edge))
                if sample is not None:
                    vel, unc, coh = sample
                    vel_vals.append(vel)
                    if math.isfinite(unc):
                        unc_vals.append(unc)
                    if math.isfinite(coh):
                        coh_vals.append(coh)

        if total == 0:
            return {
                "status": "outside_coverage",
                "spatial_support": self._support,
                "geometry": geom,
                "area_m2": area_m2,
                "perimeter_km": perim_km,
                "valid": 0,
                "total": 0,
                "inside": 0,
                "coverage": None,
                "velocity": None,
                "uncertainty": None,
                "coherence": None,
            }
        if in_raster_total == 0:
            return {
                "status": "outside_coverage",
                "spatial_support": self._support,
                "geometry": geom,
                "area_m2": area_m2,
                "perimeter_km": perim_km,
                "valid": 0,
                "total": total,
                "inside": in_raster_total,
                "coverage": 0.0,
                "velocity": None,
                "uncertainty": None,
                "coherence": None,
            }

        coverage = 100.0 * len(vel_vals) / total
        if not vel_vals:
            return {
                "status": "masked_out",
                "spatial_support": self._support,
                "geometry": geom,
                "area_m2": area_m2,
                "perimeter_km": perim_km,
                "valid": 0,
                "total": total,
                "inside": in_raster_total,
                "coverage": coverage,
                "velocity": None,
                "uncertainty": None,
                "coherence": None,
            }

        vel_sorted = sorted(vel_vals)
        mean_v = sum(vel_sorted) / len(vel_sorted)
        var_v = sum((x - mean_v) ** 2 for x in vel_sorted) / len(vel_sorted)
        return {
            "status": "measured" if coverage >= 99.999 else "partial_coverage",
            "spatial_support": self._support,
            "geometry": geom,
            "area_m2": area_m2,
            "perimeter_km": perim_km,
            "valid": len(vel_sorted),
            "total": total,
            "inside": in_raster_total,
            "coverage": coverage,
            "velocity": {
                "mean": mean_v,
                "median": _quantile_linear(vel_sorted, 0.5),
                "sd": math.sqrt(var_v),
                "min": vel_sorted[0],
                "max": vel_sorted[-1],
                "p05": _quantile_linear(vel_sorted, 0.05),
                "p10": _quantile_linear(vel_sorted, 0.10),
                "p90": _quantile_linear(vel_sorted, 0.90),
                "p95": _quantile_linear(vel_sorted, 0.95),
                "histogram": _build_histogram(vel_sorted, 10),
            },
            "uncertainty": statistics.median(unc_vals) if unc_vals else None,
            "coherence": statistics.median(coh_vals) if coh_vals else None,
        }

    def _analyze_grid_fallback(self, geom: dict[str, Any]) -> dict[str, Any]:
        cells = self._grid_stats.get("cells", [])
        if geom["type"] == "Point":
            lon, lat = geom["coordinates"]
            best_row = None
            best_d2 = math.inf
            for row in cells:
                dlon = (row[0] - lon) * math.cos(math.radians(lat))
                dlat = row[1] - lat
                d2 = dlon * dlon + dlat * dlat
                if d2 < best_d2:
                    best_d2 = d2
                    best_row = row
            # ~500m radius check (~0.0045 deg)
            if best_row is None or math.sqrt(best_d2) > 0.0055:
                return {
                    "status": "outside_coverage",
                    "spatial_support": "grid_700m_fallback",
                    "geometry": geom,
                    "area_m2": 0.0,
                    "perimeter_km": 0.0,
                    "valid": 0,
                    "total": None,
                    "coverage": None,
                    "velocity": None,
                    "uncertainty": None,
                    "coherence": None,
                }
            return {
                "status": "measured",
                "spatial_support": "grid_700m_fallback",
                "geometry": geom,
                "area_m2": 0.0,
                "perimeter_km": 0.0,
                "valid": int(best_row[2]),
                "total": None,
                "coverage": None,
                "velocity": {
                    "mean": float(best_row[4]),
                    "median": float(best_row[3]),
                    "sd": None,
                    "min": float(best_row[7]),
                    "max": float(best_row[8]),
                    "p05": None,
                    "p10": float(best_row[5]),
                    "p90": float(best_row[6]),
                    "p95": None,
                    "histogram": [],
                },
                "uncertainty": float(best_row[9]),
                "coherence": float(best_row[10]),
            }

        rings = geom["coordinates"]
        area_m2 = polygon_area_m2(rings)
        perim_km = polygon_perimeter_km(rings[0])
        outer = [(p[0], p[1]) for p in rings[0]]
        holes = [[(p[0], p[1]) for p in r] for r in rings[1:]]
        matched = [
            row
            for row in cells
            if point_in_ring(row[0], row[1], outer)
            and not any(point_in_ring(row[0], row[1], h) for h in holes)
        ]
        if not matched:
            return {
                "status": "outside_coverage",
                "spatial_support": "grid_700m_fallback",
                "geometry": geom,
                "area_m2": area_m2,
                "perimeter_km": perim_km,
                "valid": 0,
                "total": None,
                "coverage": None,
                "velocity": None,
                "uncertainty": None,
                "coherence": None,
            }
        v_meds = sorted(float(r[3]) for r in matched)
        mean_v = sum(float(r[4]) * int(r[2]) for r in matched) / sum(int(r[2]) for r in matched)
        return {
            "status": "measured",
            "spatial_support": "grid_700m_fallback",
            "geometry": geom,
            "area_m2": area_m2,
            "perimeter_km": perim_km,
            "valid": sum(int(r[2]) for r in matched),
            "total": None,
            "coverage": None,
            "velocity": {
                "mean": mean_v,
                "median": _quantile_linear(v_meds, 0.5),
                "sd": None,
                "min": min(float(r[7]) for r in matched),
                "max": max(float(r[8]) for r in matched),
                "p05": _quantile_linear(v_meds, 0.05),
                "p10": _quantile_linear(v_meds, 0.10),
                "p90": _quantile_linear(v_meds, 0.90),
                "p95": _quantile_linear(v_meds, 0.95),
                "histogram": _build_histogram(v_meds, 10),
            },
            "uncertainty": statistics.median(float(r[9]) for r in matched),
            "coherence": statistics.median(float(r[10]) for r in matched),
        }

    def analyze_area(self, geometry_payload: Any, city_id: str = "delhi_ncr") -> dict[str, Any]:
        if city_id in self._releases:
            return self._releases[city_id].analyze_area(geometry_payload, city_id)
        summary = self.get_city_summary(city_id)
        if not summary["full_b0_ready"]:
            raise ApiDataError(
                f"Area analysis requires released full B0 tiles; {city_id} currently has "
                f"{summary['availability']} only."
            )
        geom = validate_geojson_geometry(geometry_payload)
        support_mode = "native" if self._native_index is not None else "grid"
        cache_key = build_area_cache_key(
            city_id, self._raster_meta["run_id"], support_mode + ":" + self._dataset, geom
        )
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached
        stats = (
            self._analyze_native(geom)
            if support_mode == "native"
            else self._analyze_grid_fallback(geom)
        )
        result = {
            "city_id": city_id,
            "dataset": self._dataset,
            "posting_m": self._raster_meta["posting_m"],
            "source_crs_epsg": self._raster_meta["source_crs_epsg"],
            "run_id": self._raster_meta["run_id"],
            "period": [self._raster_meta["epoch_start"], self._raster_meta["epoch_end"]],
            "units": self._raster_meta["units"],
            "geometry_caveat": (
                f"{self._raster_meta['geometry']} LOS rate; positive=toward satellite. "
                "Not vertical ground truth."
            ),
            "sigma_stable_mmyr": self._raster_meta["sigma_stable_mmyr"],
            "validation_note": summary["validation_note"],
            **stats,
        }
        try:
            self._audit.record_area_query(
                city_id=city_id,
                run_id=self._raster_meta["run_id"],
                geometry=geom,
                summary=result,
            )
        except Exception as exc:
            raise OSError("Spatial audit unavailable") from exc
        self._cache.set(cache_key, result)
        return result

    def build_area_report(
        self,
        *,
        city_id: str = "delhi_ncr",
        geometry_payload: Any = None,
        area_id: str | None = None,
        title: str | None = None,
        language: str = "en",
        report_format: str = "json",
    ) -> tuple[str, Any]:
        """Generate a verified selection brief guaranteed to match /area-analysis."""
        if language not in ("en", "hi"):
            raise ApiDataError("language must be 'en' or 'hi'")
        if report_format not in ("json", "markdown", "html", "csv", "pdf"):
            raise ApiDataError("format must be one of 'json', 'markdown', 'html', 'csv', 'pdf'")

        if city_id in self._releases:
            return self._releases[city_id].build_area_report(
                city_id=city_id,
                geometry_payload=geometry_payload,
                area_id=area_id,
                title=title,
                language=language,
                report_format=report_format,
            )
        city_meta = self.get_city_summary(city_id)
        if not city_meta["full_b0_ready"]:
            raise ApiDataError("No released B0 area reports for this city.")
        if area_id and city_id in self._entries:
            raise ApiDataError("No locality archive for this release. Supply a GeoJSON geometry.")
        if geometry_payload is not None and area_id:
            raise ApiDataError("Choose geometry or area_id, not both.")
        if title:
            title = " ".join(title.split())
            if title.startswith(("=", "+", "-", "@")):
                raise ApiDataError("Spreadsheet formula prefixes are not allowed in titles.")
        ts_entry = None
        if geometry_payload is not None:
            summary = self.analyze_area(geometry_payload, city_id=city_id)
            report_title = title or (
                "Selected Point" if summary["geometry"]["type"] == "Point" else "Selected Polygon"
            )
            if summary["geometry"]["type"] == "Point" and summary["valid"] > 0:
                lon, lat = summary["geometry"]["coordinates"]
                grid = self._grid_stats

                # Context only. A nearby block never replaces a pixel measurement.
                def distance_m(row):
                    return 111195 * math.hypot(
                        (row[0] - lon) * math.cos(math.radians(lat)), row[1] - lat
                    )

                best = min(grid["cells"], key=distance_m, default=None)
                if (
                    best
                    and distance_m(best) <= grid["radius_hint_m"]
                    and len(best) > 12
                    and best[12]
                ):
                    if grid["dates"] != self._timeseries["dates"] or len(best[12]) != len(
                        grid["dates"]
                    ):
                        raise ApiDataError("Inconsistent archived block dates")
                    ts_entry = {
                        "label": f"Nearest ~{grid['cell_size_approx_m']} m block mean (not a pixel history)",
                        "source": "grid.json"
                        if city_id in self._entries
                        else "delhi_b0_grid_stats.json",
                        "center_lon_lat": best[:2],
                        "distance_m": distance_m(best),
                        "trend_class": best[11],
                        "dates": grid["dates"],
                        "series_mean_mm": [
                            None if v is None else round(v * grid["series_scale"], 1)
                            for v in best[12]
                        ],
                    }
        elif area_id:
            loc = next(
                (item for item in self._localities if item.get("id") == area_id),
                None,
            )
            if loc is None:
                raise ApiNotFoundError(f"Unknown area_id: {area_id!r}")
            report_title = title or loc["name"]
            if loc.get("timeseries_key"):
                ts_entry = self.get_timeseries(city_id, loc["timeseries_key"])
            summary = {
                "status": "archived_summary",
                "spatial_support": f"archived_{loc.get('kind', 'area')}_summary",
                "geometry": None,
                "area_id": area_id,
                "area_m2": None,
                "perimeter_km": None,
                "valid": loc.get("valid_px"),
                "total": None,
                "coverage": None,
                "velocity": {
                    "mean": None,
                    "median": loc.get("median_vel_mmyr"),
                    "sd": None,
                    "min": loc.get("peak_neg_mmyr"),
                    "max": loc.get("peak_pos_mmyr"),
                    "p05": None,
                    "p10": None,
                    "p90": None,
                    "p95": None,
                    "histogram": [],
                },
                "uncertainty": loc.get("median_std_mmyr"),
                "coherence": loc.get("median_tcoh"),
            }
        else:
            raise ApiDataError("Provide either 'geometry' (GeoJSON) or 'area_id'.")

        context = []
        if city_id in self._entries:
            licenses = sorted({a["license"] for a in self._raster_meta["release_assets"]})
        else:
            x1 = self._load_json(self.public_data_dir / "x1_nisar_delhi_crosscheck.json")
            x2 = self._load_json(self.public_data_dir / "x2_infra_hydromet_summary.json")
            licenses = [
                f"{s['title']} ({s['provider']} — {s['license']})"
                for s in self._licenses.get("sources", [])
            ]
            context = [
                f"X1 NISAR 2026-11-28..2026-12-10 r={x1['pearson_r']} (x1_nisar_delhi_crosscheck.json). One 12-day pair cannot confirm multi-year velocity.",
                f"X2 CGWB and transit proximity, 2021-2022 Open-Meteo rainfall {x2['hydromet_summary']['total_precip_mm']} mm (x2_infra_hydromet_summary.json). Regional context only. No causal inference.",
            ]
        report_payload = {
            "title": report_title,
            "city_id": city_id,
            "language": language,
            "summary": summary,
            "timeseries": ts_entry,
            "provenance": {
                "run_id": self._raster_meta["run_id"],
                "dataset": self._dataset,
                "method": "Sentinel-1 InSAR / MintPy",
                "geometry_crs": "WGS84 longitude, latitude (EPSG:4326)",
                "raster_crs": f"EPSG:{self._raster_meta['source_crs_epsg']}",
                "posting_m": self._raster_meta["posting_m"],
                "reference_latlon": self._raster_meta["reference_latlon"],
                "assets": self._raster_meta["release_assets"],
                "config_hash": self._entries.get(city_id, {}).get("config_hash"),
                "manifest_sha256": self._entries.get(city_id, {}).get("manifest_sha256"),
                "sampling": {
                    self._support: "Containing pixel for points. Equal weight per valid centre for polygons.",
                }.get(summary["spatial_support"], "Archived aggregate. No native pixel inference."),
                "context": context,
                "period": city_meta["observation_window"],
                "epoch_count": city_meta["epoch_count"],
                "geometry": city_meta["geometry"],
                "sigma_stable_mmyr": self._raster_meta["sigma_stable_mmyr"],
                "validation_note": city_meta["validation_note"],
                "limits": (
                    f"Single-track {city_meta['geometry']} motion (positive=toward satellite, not vertical). "
                    f"Stable noise floor is ±{self._raster_meta['sigma_stable_mmyr']} mm/yr. "
                    "Coherence measures signal consistency, not displacement accuracy."
                ),
                "limits_hi": (
                    f"सिंगल-ट्रैक ({city_meta['geometry']}) LOS गति (धनात्मक = उपग्रह की ओर), यह सीधे ऊर्ध्वाधर धंसाव नहीं है। "
                    f"स्थिर क्षेत्र शोर स्तर ±{self._raster_meta['sigma_stable_mmyr']} mm/yr है। Coherence सिग्नल की निरंतरता बताती है, सटीकता नहीं।"
                ),
            },
            "licenses": licenses,
        }
        if report_format == "markdown":
            return "text/markdown; charset=utf-8", render_report_markdown(report_payload, language)
        if report_format == "html":
            return "text/html; charset=utf-8", render_report_html(report_payload, language)
        if report_format == "csv":
            return "text/csv; charset=utf-8", render_report_csv(report_payload)
        if report_format == "pdf":
            return "application/pdf", render_report_pdf(report_payload, language)
        return "application/json", report_payload
