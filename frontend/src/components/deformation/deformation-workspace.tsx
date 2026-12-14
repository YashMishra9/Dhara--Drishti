"use client";

import { useState } from "react";
import dynamic from "next/dynamic";
import type { CityProfile, DelhiB0RasterMeta } from "@/lib/data/types";
import type { DeformationLayerState } from "./deformation-map";
import { MapInfoDrawer } from "./map-info-drawer";
import { AreaInspectorPanel, type SelectedAreaData } from "./area-inspector-panel";

const DeformationMap = dynamic(
  () => import("./deformation-map").then((m) => m.DeformationMap),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-full min-h-[500px] items-center justify-center bg-[#121311] font-mono text-xs text-[#8e9088]">
        Loading verified B0 LOS deformation velocity map...
      </div>
    ),
  }
);

export function DeformationWorkspace({
  cities,
  delhiB0Raster,
}: {
  cities: CityProfile[];
  delhiB0Raster: DelhiB0RasterMeta;
}) {
  const [selectedCityId, setSelectedCityId] = useState<CityProfile["cityId"]>("delhi_ncr");
  const [basemapFallback, setBasemapFallback] = useState(false);
  const [selectedArea, setSelectedArea] = useState<SelectedAreaData | null>(null);
  const [quickJumpRequest, setQuickJumpRequest] = useState<{ id: string; seq: number } | null>(
    null
  );
  const [layers, setLayers] = useState<DeformationLayerState>({
    uncertainty: false,
    temporalCoherence: false,
    mask: false,
    districts: true,
    wards: false,
    hotspots: true,
    referencePoint: true,
    aoi: true,
    literatureAnchors: false,
    opacity: 0.85,
  });

  const activeCity = cities.find((c) => c.cityId === selectedCityId) ?? cities[0];

  function handleQuickJump(id: string) {
    setSelectedCityId("delhi_ncr");
    setQuickJumpRequest((prev) => ({ id, seq: (prev?.seq ?? 0) + 1 }));
  }

  return (
    <div className="flex flex-col">
      <div className="flex flex-col lg:h-[calc(100vh-68px)] lg:flex-row lg:overflow-hidden">
        <div className="flex min-w-0 flex-1 flex-col border-white/[0.08] lg:border-r">
          <DeformationMap
            cities={cities}
            selectedCityId={selectedCityId}
            onSelectCity={setSelectedCityId}
            delhiB0Raster={delhiB0Raster}
            layers={layers}
            onBasemapStatusChange={setBasemapFallback}
            selectedArea={selectedArea}
            onSelectArea={setSelectedArea}
            quickJumpRequest={quickJumpRequest}
          />
        </div>

        <MapInfoDrawer
          city={activeCity}
          rasterMeta={delhiB0Raster}
          layers={layers}
          onChangeLayers={setLayers}
          basemapFallback={basemapFallback}
        />
      </div>

      {selectedCityId === "delhi_ncr" && (
        <div id="area-inspector">
          <AreaInspectorPanel
            area={selectedArea}
            onSelectQuickId={handleQuickJump}
            onClose={() => setSelectedArea(null)}
          />
        </div>
      )}
    </div>
  );
}
