"""Unit tests for the PH-02 CGWB groundwater well audit CLI and parsers.

All inputs in this module are clearly labeled SYNTHETIC TEST FIXTURES running on
pure CPU with zero network access.
"""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path


def _load_audit_module():
    script_path = Path(__file__).resolve().parents[1] / "scripts" / "audit_ph02_cgwb.py"
    spec = importlib.util.spec_from_file_location("audit_ph02_cgwb", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


audit_mod = _load_audit_module()


class TestCgwbAudit(unittest.TestCase):
    def test_parse_datetime_and_box_area(self) -> None:
        dt = audit_mod.parse_cgwb_datetime("30-11-2022 06:00")
        self.assertIsNotNone(dt)
        assert dt is not None
        self.assertEqual((dt.year, dt.month, dt.day), (2022, 11, 30))
        self.assertIsNone(audit_mod.parse_cgwb_datetime("invalid-date"))

        area = audit_mod.box_area_km2((77.00, 28.48, 77.13, 28.62))
        self.assertGreater(area, 190.0)
        self.assertLess(area, 205.0)

    def test_run_audit_on_synthetic_manual_and_telemetry_csvs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            in_dir = Path(tmp) / "in"
            out_dir = Path(tmp) / "out"
            in_dir.mkdir()

            header_manual = [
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
            # SYNTHETIC TEST FIXTURE: Delhi manual CSV with 2 co-located stations inside SW pilot + 1 invalid row
            dl_rows = [
                [
                    "1",
                    "Well A [SYNTHETIC]",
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
                    "28.5800",
                    "77.0500",
                    "",
                    "10-01-2021 00:00",
                    "12.5",
                ],
                [
                    "2",
                    "Well A [SYNTHETIC]",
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
                    "28.5800",
                    "77.0500",
                    "",
                    "30-11-2022 06:00",
                    "nan",
                ],
                [
                    "3",
                    "Well B [SYNTHETIC]",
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
                    "28.5800",
                    "77.0500",
                    "",
                    "30-05-2023 06:00",
                    "13.1",
                ],
                [
                    "4",
                    "Outside Pilot",
                    "CGWB",
                    "7",
                    "Delhi",
                    "80",
                    "NORTH WEST",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "",
                    "28.7500",
                    "77.0900",
                    "",
                    "10-01-2021 00:00",
                    "9.0",
                ],
            ]
            with (in_dir / "manual_dl_2021_2025.csv").open("w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(header_manual)
                writer.writerows(dl_rows)

            header_tel = header_manual[:-1] + ["Groundwater Level Telemetry 6 Hourly (meter)"]
            tel_rows = [
                [
                    "1",
                    "Well A Telemetry [SYNTHETIC]",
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
                    "28.5800",
                    "77.0500",
                    "",
                    "24-11-2022 00:00",
                    "12.8",
                ],
                [
                    "2",
                    "Well A Telemetry [SYNTHETIC]",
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
                    "28.5800",
                    "77.0500",
                    "",
                    "01-06-2024 06:00",
                    "14.2",
                ],
            ]
            with (in_dir / "tel_dl_2021_2025.csv").open("w", encoding="utf-8", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(header_tel)
                writer.writerows(tel_rows)

            payload = audit_mod.run_audit(in_dir, out_dir, fetch=False, probe_tls=False)
            self.assertEqual(len(payload["resources"]), 2)
            self.assertIn("manual_gj_2021_2025", payload["missing_resources"])

            sw = payload["city_box_summary"]["delhi_ncr_pilot_sw"]
            manual_sw = sw["by_mode"]["manual_quarterly"]
            self.assertEqual(manual_sw["station_names"], 2)
            # Both synthetic stations share (28.5800, 77.0500), so unique coordinate clusters == 1
            self.assertEqual(manual_sw["unique_coord_clusters_4dp"], 1)
            # Only Well A has finite 2021-2022 reading; Well B is 2023 only
            self.assertEqual(manual_sw["active_2021_2022_stations"], 1)
            self.assertEqual(manual_sw["active_2023_2025_stations"], 1)

            audit_json = json.loads((out_dir / "cgwb_well_audit.json").read_text(encoding="utf-8"))
            self.assertEqual(audit_json["schema_version"], "1.0")
            with (out_dir / "cgwb_stations_in_boxes.csv").open(
                "r", encoding="utf-8", newline=""
            ) as fh:
                csv_rows = list(csv.DictReader(fh))
            self.assertGreaterEqual(len(csv_rows), 3)


if __name__ == "__main__":
    unittest.main()
