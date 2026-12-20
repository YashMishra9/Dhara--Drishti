"use client";

import { useMemo, useState } from "react";
import { useReadingMode } from "@/lib/mode-context";
import { releaseFor } from "@/lib/data/releases";
import { useWorkspace } from "@/components/layout/app-shell";
import { usePathname } from "next/navigation";
import dynamic from "next/dynamic";
import type { CityProfile, DelhiB0RasterMeta } from "@/lib/data/types";
import type { DeformationLayerState } from "./deformation-map";
import { MapInfoDrawer } from "./map-info-drawer";
import {
  AreaInspectorPanel,
  type SelectedAreaData,
} from "./area-inspector-panel";
import { usePublishPageContext } from "@/lib/chat/chat-context";

const DeformationMap = dynamic(
  () => import("./deformation-map").then((m) => m.DeformationMap),
  {
    ssr: false,
    loading: () => (
      <div className="flex h-full min-h-[500px] items-center justify-center bg-canvas font-mono text-xs text-muted">
        Loading verified B0 LOS deformation velocity map...
      </div>
    ),
  },
);

export function DeformationWorkspace(props: {
  cities: CityProfile[];
  delhiB0Raster: DelhiB0RasterMeta;
}) {
  const { city } = useWorkspace();
  return <CityWorkspace key={city} {...props} />;
}
function CityWorkspace({
  cities,
  delhiB0Raster,
}: {
  cities: CityProfile[];
  delhiB0Raster: DelhiB0RasterMeta;
}) {
  const { city: selectedCityId, setCity: setSelectedCityId } = useWorkspace();
  const product = releaseFor(selectedCityId);
  const path = usePathname();
  const [basemapFallback, setBasemapFallback] = useState(false);
  const [selectedArea, setSelectedArea] = useState<SelectedAreaData | null>(
    null,
  );
  const [quickJumpRequest, setQuickJumpRequest] = useState<{
    id: string;
    seq: number;
  } | null>(null);
  const { isAdvanced } = useReadingMode();
  const [settings, setLayers] = useState<DeformationLayerState>({
    velocity: true,
    uncertainty: false,
    temporalCoherence: false,
    mask: false,
    districts: selectedCityId === "delhi_ncr",
    wards: false,
    transitCorridors: false,
    hotspots: !!product?.meta.overlay_urls.hotspotsGeojson,
    referencePoint: true,
    aoi: true,
    literatureAnchors: false,
    opacity: 0.85,
  });

  const layers = useMemo(
    () =>
      isAdvanced
        ? settings
        : {
            ...settings,
            velocity:
              settings.velocity || settings.temporalCoherence || settings.mask,
            mask: false,
            temporalCoherence: false,
            wards: false,
            literatureAnchors: false,
            aoi: true,
          },
    [settings, isAdvanced],
  );
  const activeCity =
    cities.find((c) => c.cityId === selectedCityId) ?? cities[0];

  const activeLayerNames = useMemo(() => {
    const enabled = layers.velocity ? ["B0 LOS Velocity"] : [];
    if (layers.uncertainty) enabled.push("Velocity Uncertainty (1σ)");
    if (layers.temporalCoherence) enabled.push("Temporal Coherence");
    if (layers.mask) enabled.push("Valid Quality Mask");
    if (layers.districts) enabled.push("NCR Districts");
    if (layers.wards) enabled.push("Delhi Wards");
    if (layers.transitCorridors) enabled.push("Transit Corridors (Screening)");
    if (layers.hotspots) enabled.push("Hotspot Outlines");
    if (layers.literatureAnchors) enabled.push("Published Literature Pins");
    return enabled;
  }, [layers]);

  usePublishPageContext(path, {
    pageTitle: "Ground Movement Map",
    summary: `Interactive MapLibre GIS workspace focused on ${activeCity.name}.`,
    activeCityId: activeCity.cityId,
    activeCityName: activeCity.name,
    activeLayers: product ? activeLayerNames : [],
    selectedArea:
      product && selectedArea
        ? {
            id: selectedArea.id,
            name: selectedArea.title,
            kind: selectedArea.kind,
            velocityMmYr: selectedArea.meanVelMmyr,
            medianVelocityMmYr: selectedArea.medianVelMmyr,
            uncertaintyMmYr: selectedArea.medianStdMmyr,
            temporalCoherence: selectedArea.medianTcoh ?? null,
            cumulativeDispMm:
              selectedArea.seriesMeanMm &&
              Number.isFinite(selectedArea.seriesMeanMm.at(-1))
                ? selectedArea.seriesMeanMm[
                    selectedArea.seriesMeanMm.length - 1
                  ]
                : null,
            validPixels: selectedArea.validPx,
            measurementPeriod: `${product.meta.epoch_start} to ${product.meta.epoch_end} (${product.meta.epoch_count} epochs)`,
            provenance: selectedArea.subtitle,
          }
        : null,
  });

  function handleQuickJump(id: string) {
    setSelectedCityId("delhi_ncr");
    setQuickJumpRequest((prev) => ({ id, seq: (prev?.seq ?? 0) + 1 }));
  }

  return (
    <div className="flex flex-col">
      {selectedCityId === "delhi_ncr" && (
        <link
          rel="preload"
          as="fetch"
          href="/data/delhi_b0_timeseries.json"
          crossOrigin="anonymous"
        />
      )}
      <div className="map-stage">
        <div className="min-w-0 map-host">
          <DeformationMap
            cities={cities}
            selectedCityId={selectedCityId}

            delhiB0Raster={product?.meta ?? delhiB0Raster}
            setLayers={setLayers}
            layers={layers}
            onBasemapStatusChange={setBasemapFallback}
            selectedArea={selectedArea}
            onSelectArea={setSelectedArea}
            quickJumpRequest={quickJumpRequest}
          />
        </div>

        <MapInfoDrawer
          area={selectedArea}
          city={activeCity}
          rasterMeta={product?.meta ?? delhiB0Raster}
          layers={layers}
          onChangeLayers={setLayers}
          basemapFallback={basemapFallback}
        />
      </div>

      {selectedCityId === "delhi_ncr" && (
        <div id="area-inspector" className="mt-6">
          <p className="kicker mb-3">Area inspector · Delhi NCR</p>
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
