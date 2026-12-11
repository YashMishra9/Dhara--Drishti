"""Unit and MOD-08/MOD-09 schema tests for NWDP CGWB head-trend estimation.

All CGWB CSV and velocity grid inputs in this module are clearly labeled
SYNTHETIC TEST FIXTURES running on pure CPU.
"""

from __future__ import annotations

import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

import numpy as np

from dhara_drishti.evaluation import RasterGrid, check_cgwb_correlation
from dhara_drishti.evaluation.cgwb import (
    _project_wgs84_to_utm,
    build_cgwb_correlation_inputs,
    estimate_cgwb_head_trends,
    parse_cgwb_nwdp_csv,
)
from dhara_drishti.mapping import CGWBWellObservation

_MANUAL_HEADER = [
    "SlNo",
    "Station",
    "Agency",
    "State LGD Code",
    "State",
    "District LGD Code",
    "District",
    "Tehsil",
    "Block",
    "Village",
    "River",
    "Basin",
    "Tributary",
    "Subtributary",
    "SubSubtributary",
    "Local River",
    "Latitude",
    "Longitude",
    "RL_MSL",
    "Data Acquisition Time",
    "Groundwater Level Quarterly Manual (meter)",
]


class TestCgwbTrends(unittest.TestCase):
    def test_spike_screening_monthly_agg_and_deduplication(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            manual_csv = tmp_dir / "manual.csv"
            tel_csv = tmp_dir / "tel.csv"

            # SYNTHETIC TEST FIXTURE: W1 falling +2.0 m/yr; W1_Dup renamed at exact same coord (shorter span);
            # W2 steady 0.0 m/yr; W3 falling +1.0 m/yr
            m_rows = [
                [
                    "1",
                    "W1 [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "SOUTH WEST",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.5400",
                    "77.0500",
                    "",
                    "15-01-2021 06:00",
                    "10.0",
                ],
                [
                    "2",
                    "W1 [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "SOUTH WEST",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.5400",
                    "77.0500",
                    "",
                    "15-07-2021 06:00",
                    "11.0",
                ],
                [
                    "3",
                    "W1 [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "SOUTH WEST",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.5400",
                    "77.0500",
                    "",
                    "15-01-2022 06:00",
                    "12.0",
                ],
                [
                    "4",
                    "W1 [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "SOUTH WEST",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.5400",
                    "77.0500",
                    "",
                    "15-01-2023 06:00",
                    "14.0",
                ],
                # Co-located renamed duplicate (fewer epochs -> deduplicated out)
                [
                    "5",
                    "W1_Dup [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "NEW",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.5400",
                    "77.0500",
                    "",
                    "15-01-2022 06:00",
                    "12.0",
                ],
                [
                    "6",
                    "W1_Dup [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "NEW",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.5400",
                    "77.0500",
                    "",
                    "15-06-2022 06:00",
                    "12.8",
                ],
                [
                    "7",
                    "W1_Dup [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "NEW",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.5400",
                    "77.0500",
                    "",
                    "15-12-2022 06:00",
                    "13.5",
                ],
                # W2 stable
                [
                    "8",
                    "W2 [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "WEST",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.6000",
                    "77.0800",
                    "",
                    "15-01-2021 06:00",
                    "8.0",
                ],
                [
                    "9",
                    "W2 [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "WEST",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.6000",
                    "77.0800",
                    "",
                    "15-01-2022 06:00",
                    "8.0",
                ],
                [
                    "10",
                    "W2 [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "WEST",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.6000",
                    "77.0800",
                    "",
                    "15-01-2023 06:00",
                    "8.0",
                ],
            ]
            with manual_csv.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(_MANUAL_HEADER)
                writer.writerows(m_rows)

            tel_header = _MANUAL_HEADER[:-1] + ["Groundwater Level Telemetry 6 Hourly (meter)"]
            # W3 6-hourly telemetry with extreme 45.0m transient sensor spike inside clean +1.0 m/yr ramp
            t_rows = [
                [
                    "1",
                    "W3 [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "SOUTH WEST",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.5700",
                    "77.0300",
                    "",
                    "15-01-2021 00:00",
                    "10.0",
                ],
                [
                    "2",
                    "W3 [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "SOUTH WEST",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.5700",
                    "77.0300",
                    "",
                    "15-01-2021 06:00",
                    "10.02",
                ],
                [
                    "3",
                    "W3 [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "SOUTH WEST",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.5700",
                    "77.0300",
                    "",
                    "15-07-2021 00:00",
                    "10.5",
                ],
                [
                    "4",
                    "W3 [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "SOUTH WEST",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.5700",
                    "77.0300",
                    "",
                    "15-07-2021 06:00",
                    "45.0",
                ],
                [
                    "5",
                    "W3 [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "SOUTH WEST",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.5700",
                    "77.0300",
                    "",
                    "15-01-2022 00:00",
                    "11.0",
                ],
                [
                    "6",
                    "W3 [SYNTHETIC]",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "SOUTH WEST",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.5700",
                    "77.0300",
                    "",
                    "15-01-2023 00:00",
                    "12.0",
                ],
            ]
            with tel_csv.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(tel_header)
                writer.writerows(t_rows)

            records = parse_cgwb_nwdp_csv(
                [manual_csv, tel_csv],
                bbox_wsen=(77.00, 28.48, 77.13, 28.62),
                start_date=date(2021, 1, 1),
                end_date=date(2023, 12, 31),
            )
            trends = estimate_cgwb_head_trends(records, utm_epsg=32643)
            # W1_Dup must be deduplicated cleanly leaving 3 unique well clusters
            self.assertEqual(
                [t.station_id for t in trends],
                ["W1 [SYNTHETIC]", "W2 [SYNTHETIC]", "W3 [SYNTHETIC]"],
            )

            by_id = {t.station_id: t for t in trends}
            self.assertAlmostEqual(by_id["W1 [SYNTHETIC]"].trend_mbgl_per_yr, 2.0, delta=0.05)
            self.assertAlmostEqual(by_id["W2 [SYNTHETIC]"].trend_mbgl_per_yr, 0.0, delta=0.02)
            # Spike at 45.0m was removed cleanly so slope matches +1.0 m/yr
            self.assertEqual(by_id["W3 [SYNTHETIC]"].outliers_removed, 1)
            self.assertAlmostEqual(by_id["W3 [SYNTHETIC]"].trend_mbgl_per_yr, 1.0, delta=0.05)

            # Check MOD-09 CGWBWellObservation compatibility
            obs = CGWBWellObservation(**by_id["W1 [SYNTHETIC]"].to_mapping_well_dict())
            self.assertEqual(obs.station_id, "W1 [SYNTHETIC]")

            # Check MOD-08 check_cgwb_correlation integration
            xmin, ymax = _project_wgs84_to_utm(28.62, 77.00, 32643)
            px = 250.0
            rows, cols = 80, 80
            tf = (px, 0.0, xmin - 500.0, 0.0, -px, ymax + 500.0)
            vel = np.zeros((rows, cols), dtype=np.float64)
            for t in trends:
                col = int((t.utm_x - tf[2]) / px)
                row = int((t.utm_y - tf[5]) / (-px))
                # Subsidence proportional to -20 * depth drop rate
                vel[max(0, row - 2) : row + 3, max(0, col - 2) : col + 3] = (
                    -20.0 * t.trend_mbgl_per_yr
                )
            grid = RasterGrid(vel, np.ones((rows, cols), dtype=bool), crs_epsg=32643, transform=tf)
            well_xy, well_rates = build_cgwb_correlation_inputs(trends)
            corr = check_cgwb_correlation(grid, well_xy, well_rates, buffer_radius_m=500.0)
            self.assertEqual(corr.n_wells, 3)
            self.assertLess(corr.pearson_r or 0.0, -0.95)

    def test_negative_telemetry_normalized_before_combine(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            manual_csv = tmp_dir / "manual.csv"
            tel_csv = tmp_dir / "tel.csv"
            with manual_csv.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(_MANUAL_HEADER)
                for i, (dt_str, val) in enumerate(
                    [("15-01-2021 06:00", "10.0"), ("15-01-2022 06:00", "12.0")], start=1
                ):
                    writer.writerow(
                        [
                            str(i),
                            "Salt Lake Pz_1 [SYNTHETIC]",
                            "CGWB",
                            "19",
                            "West Bengal",
                            "9999",
                            "KOLKATA",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "22.5760",
                            "88.4385",
                            "",
                            dt_str,
                            val,
                        ]
                    )

            tel_header = _MANUAL_HEADER[:-1] + ["Groundwater Level Telemetry 6 Hourly (meter)"]
            with tel_csv.open("w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(tel_header)
                for i, (dt_str, val) in enumerate(
                    [
                        ("15-01-2023 06:00", "-14.0"),
                        ("15-01-2024 06:00", "-16.0"),
                        ("15-01-2025 06:00", "-18.0"),
                    ],
                    start=1,
                ):
                    writer.writerow(
                        [
                            str(i),
                            "Salt Lake Pz_1 [SYNTHETIC]",
                            "CGWB",
                            "19",
                            "West Bengal",
                            "9999",
                            "KOLKATA",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "",
                            "22.5760",
                            "88.4385",
                            "",
                            dt_str,
                            val,
                        ]
                    )

            records = parse_cgwb_nwdp_csv(
                [manual_csv, tel_csv],
                bbox_wsen=(88.30, 22.47, 88.45, 22.63),
                start_date="2021-01-01",
                end_date="2025-12-31",
            )
            trends = estimate_cgwb_head_trends(records, utm_epsg=32645)
            self.assertEqual(len(trends), 1)
            tr = trends[0]
            self.assertEqual(tr.source_mode, "combined")
            self.assertEqual(tr.outliers_removed, 0)
            self.assertAlmostEqual(tr.mean_depth_mbgl, 14.0, delta=0.1)
            self.assertAlmostEqual(tr.trend_mbgl_per_yr, 2.0, delta=0.05)


if __name__ == "__main__":
    unittest.main()
