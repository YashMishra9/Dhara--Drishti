"use client";

import { useState } from "react";
import dynamic from "next/dynamic";
import { dharaClient } from "@/lib/data/client";
import type { CityProfile } from "@/lib/data/types";
import type { DeformationLayerState } from "@/components/deformation/deformation-map";
import { MapInfoDrawer } from "@/components/deformation/map-info-drawer";

const DeformationMap = dynamic(
  () => import("@/components/deformation/deformation-map").then((m) => m.DeformationMap),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-full min-h-[500px] items-center justify-center bg-[#121311] font-mono text-xs text-[#8e9088]">
        Loading interactive ground movement map...
      </div>
    ),
  }
);

export default function DeformationPage() {
  const { cities, residualOffsets, anchorOverlay, ph04 } = dharaClient.getDeformation();
  const [selectedCityId, setSelectedCityId] = useState<CityProfile["cityId"]>("delhi_ncr");
  const [basemapFallback, setBasemapFallback] = useState(false);
  const [layers, setLayers] = useState<DeformationLayerState>({
    coherence: true,
    mask: false,
    demoVelocity: false,
    qcGrid: true,
    anchors: true,
    aoi: true,
    opacity: 0.78,
  });

  const activeCity = cities.find((c) => c.cityId === selectedCityId) ?? cities[0];

  return (
    <div className="flex flex-col lg:h-[calc(100vh-69px)] lg:flex-row">
      <div className="min-w-0 flex-1 border-white/[0.08] lg:border-r">
        <DeformationMap
          cities={cities}
          selectedCityId={selectedCityId}
          onSelectCity={setSelectedCityId}
          residualOffsets={residualOffsets}
          anchorOverlay={anchorOverlay}
          layers={layers}
          onBasemapStatusChange={setBasemapFallback}
        />
      </div>
      <MapInfoDrawer
        city={activeCity}
        ph04={ph04}
        layers={layers}
        onChangeLayers={setLayers}
        basemapFallback={basemapFallback}
      />
    </div>
  );
}
