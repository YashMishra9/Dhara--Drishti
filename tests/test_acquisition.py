import sys
from datetime import date
from types import SimpleNamespace

from dhara_drishti.acquisition.sentinel1 import query_sar_inventory
from dhara_drishti.config import CityConfig


def test_catalog_gaps_are_per_burst(monkeypatch):
    city = CityConfig(
        "synthetic", (76, 28, 78, 29), 32643, 1, "ascending", date(2020, 1, 1), date(2020, 3, 1)
    )
    features = []
    for burst, day in ((1, 1), (1, 1), (2, 13), (1, 25)):
        features.append(
            {
                "properties": {
                    "sceneName": f"S1_{burst}_IW1_202001{day:02}T000000_VV_FIXTURE-BURST",
                    "startTime": f"2020-01-{day:02}T00:00:00Z",
                }
            }
        )

    def fake_search(**query):
        assert query["processingLevel"] == ["BURST"]
        assert query["relativeOrbit"] == 1
        return SimpleNamespace(geojson=lambda: {"features": features})

    monkeypatch.setitem(
        sys.modules,
        "asf_search",
        SimpleNamespace(
            geo_search=fake_search,
            PLATFORM=SimpleNamespace(SENTINEL1="Sentinel-1"),
            PRODUCT_TYPE=SimpleNamespace(BURST="BURST"),
        ),
    )
    inventory = query_sar_inventory(city)
    assert [(gap.burst_id, gap.days) for gap in inventory.gaps] == [("1_IW1_VV", 24)]
