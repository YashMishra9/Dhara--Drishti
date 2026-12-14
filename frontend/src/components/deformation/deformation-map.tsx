"use client";

import { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import {
  Compass,
  Info,
  Maximize2,
  Minimize2,
  RotateCcw,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import type { CityProfile, DelhiB0RasterMeta } from "@/lib/data/types";
import { cn } from "@/lib/utils";

export interface DeformationLayerState {
  uncertainty: boolean;
  temporalCoherence: boolean;
  mask: boolean;
  hotspots: boolean;
  referencePoint: boolean;
  aoi: boolean;
  literatureAnchors: boolean;
  opacity: number;
}

function buildGraticuleGeoJson() {
  const features = [];
  for (let lon = 68; lon <= 92; lon += 1) {
    features.push({
      type: "Feature" as const,
      geometry: {
        type: "LineString" as const,
        coordinates: [
          [lon, 18],
          [lon, 34],
        ],
      },
      properties: {},
    });
  }
  for (let lat = 18; lat <= 34; lat += 1) {
    features.push({
      type: "Feature" as const,
      geometry: {
        type: "LineString" as const,
        coordinates: [
          [68, lat],
          [92, lat],
        ],
      },
      properties: {},
    });
  }
  return { type: "FeatureCollection" as const, features };
}

function syncMapLayers(
  map: maplibregl.Map,
  layers: DeformationLayerState,
  selectedCityId: CityProfile["cityId"]
) {
  const setVis = (id: string, visible: boolean) => {
    if (map.getLayer(id)) {
      map.setLayoutProperty(id, "visibility", visible ? "visible" : "none");
    }
  };

  const isDelhi = selectedCityId === "delhi_ncr";
  setVis("b0-velocity-layer", isDelhi);
  setVis("b0-uncertainty-layer", layers.uncertainty && isDelhi);
  setVis("b0-tcoh-layer", layers.temporalCoherence && isDelhi);
  setVis("b0-mask-layer", layers.mask && isDelhi);
  setVis("hotspots-fill", layers.hotspots && isDelhi);
  setVis("hotspots-outline", layers.hotspots && isDelhi);
  setVis("reference-point-layer", layers.referencePoint && isDelhi);
  setVis("literature-layer", layers.literatureAnchors);
  setVis("aoi-outline", layers.aoi);

  if (map.getLayer("b0-velocity-layer")) {
    const velOpacity = layers.uncertainty ? Math.min(0.28, layers.opacity * 0.35) : layers.opacity;
    map.setPaintProperty("b0-velocity-layer", "raster-opacity", velOpacity);
  }
  for (const rasterId of ["b0-uncertainty-layer", "b0-tcoh-layer", "b0-mask-layer"]) {
    if (map.getLayer(rasterId)) {
      map.setPaintProperty(rasterId, "raster-opacity", layers.opacity);
    }
  }
}

export function DeformationMap({
  cities,
  selectedCityId,
  onSelectCity,
  delhiB0Raster,
  layers,
  onBasemapStatusChange,
}: {
  cities: CityProfile[];
  selectedCityId: CityProfile["cityId"];
  onSelectCity: (id: CityProfile["cityId"]) => void;
  delhiB0Raster: DelhiB0RasterMeta;
  layers: DeformationLayerState;
  onBasemapStatusChange?: (fallbackActive: boolean) => void;
}) {
  const wrapperRef = useRef<HTMLDivElement | null>(null);
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const latestStateRef = useRef({ layers, selectedCityId });
  latestStateRef.current = { layers, selectedCityId };

  const [cursorCoords, setCursorCoords] = useState<{ lat: number; lon: number } | null>(null);
  const [fullscreen, setFullscreen] = useState(false);
  const [basemapFallback, setBasemapFallback] = useState(false);

  const activeCity = cities.find((c) => c.cityId === selectedCityId) ?? cities[0];

  useEffect(() => {
    const container = mapContainerRef.current;
    if (!container || mapRef.current) return;

    const aoiGeoJson = {
      type: "FeatureCollection" as const,
      features: cities.map((c) => {
        const [w, s, e, n] = c.aoiBounds;
        return {
          type: "Feature" as const,
          properties: { cityId: c.cityId, name: c.name, role: c.role },
          geometry: {
            type: "Polygon" as const,
            coordinates: [
              [
                [w, s],
                [e, s],
                [e, n],
                [w, n],
                [w, s],
              ],
            ],
          },
        };
      }),
    };

    const refGeoJson = {
      type: "FeatureCollection" as const,
      features: [
        {
          type: "Feature" as const,
          properties: {
            name: "Locked Reference Point (Stable Scatterer)",
            vel: "-0.24 mm/yr",
            tcoh: "0.986",
            note: "All Delhi B0 LOS velocities are relative to this 230/230 connected urban scatterer at [28.61864°N, 77.03276°E].",
          },
          geometry: {
            type: "Point" as const,
            coordinates: [delhiB0Raster.reference_latlon[1], delhiB0Raster.reference_latlon[0]],
          },
        },
      ],
    };

    const literatureGeoJson = {
      type: "FeatureCollection" as const,
      features: cities.flatMap((c) =>
        c.publishedLiterature.zones
          .filter((z) => !z.name.includes("DEC-19"))
          .map((z) => ({
            type: "Feature" as const,
            properties: {
              cityId: c.cityId,
              name: z.name,
              expectedSign: z.expectedSign,
              note: z.note,
            },
            geometry: {
              type: "Point" as const,
              coordinates: [z.lon, z.lat],
            },
          }))
      ),
    };

    const tileUrl =
      process.env.NEXT_PUBLIC_BASEMAP_TILE_URL ||
      "https://services.arcgisonline.com/arcgis/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}";
    const labelTileUrl =
      "https://services.arcgisonline.com/arcgis/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}";

    const map = new maplibregl.Map({
      container,
      canvasContextAttributes: { preserveDrawingBuffer: true },
      style: {
        version: 8,
        sources: {
          "dark-basemap-src": {
            type: "raster",
            tiles: [tileUrl],
            tileSize: 256,
            attribution: "&copy; Esri, HERE, Garmin, OpenStreetMap",
          },
          "dark-labels-src": {
            type: "raster",
            tiles: [labelTileUrl],
            tileSize: 256,
          },
          graticule: {
            type: "geojson",
            data: buildGraticuleGeoJson(),
          },
          "b0-velocity": {
            type: "image",
            url: delhiB0Raster.overlay_urls.velocity,
            coordinates: delhiB0Raster.wgs84_coordinates_quad,
          },
          "b0-uncertainty": {
            type: "image",
            url: delhiB0Raster.overlay_urls.uncertainty,
            coordinates: delhiB0Raster.wgs84_coordinates_quad,
          },
          "b0-tcoh": {
            type: "image",
            url: delhiB0Raster.overlay_urls.temporalCoherence,
            coordinates: delhiB0Raster.wgs84_coordinates_quad,
          },
          "b0-mask": {
            type: "image",
            url: delhiB0Raster.overlay_urls.validMask,
            coordinates: delhiB0Raster.wgs84_coordinates_quad,
          },
          "b0-hotspots": {
            type: "geojson",
            data: delhiB0Raster.overlay_urls.hotspotsGeojson,
          },
          "city-aoi": {
            type: "geojson",
            data: aoiGeoJson,
          },
          "literature-anchors": {
            type: "geojson",
            data: literatureGeoJson,
          },
          "reference-point": {
            type: "geojson",
            data: refGeoJson,
          },
        },
        layers: [
          {
            id: "bg",
            type: "background",
            paint: { "background-color": "#121311" },
          },
          {
            id: "dark-basemap",
            type: "raster",
            source: "dark-basemap-src",
            paint: { "raster-opacity": 0.92 },
          },
          {
            id: "graticule-lines",
            type: "line",
            source: "graticule",
            paint: { "line-color": "#2b2c25", "line-width": 0.6, "line-opacity": 0.45 },
          },
          {
            id: "b0-velocity-layer",
            type: "raster",
            source: "b0-velocity",
            paint: { "raster-opacity": 0.82, "raster-resampling": "nearest" },
          },
          {
            id: "b0-uncertainty-layer",
            type: "raster",
            source: "b0-uncertainty",
            layout: { visibility: "none" },
            paint: { "raster-opacity": 0.85, "raster-resampling": "nearest" },
          },
          {
            id: "b0-tcoh-layer",
            type: "raster",
            source: "b0-tcoh",
            layout: { visibility: "none" },
            paint: { "raster-opacity": 0.78, "raster-resampling": "nearest" },
          },
          {
            id: "b0-mask-layer",
            type: "raster",
            source: "b0-mask",
            layout: { visibility: "none" },
            paint: { "raster-opacity": 0.65, "raster-resampling": "nearest" },
          },
          {
            id: "dark-labels",
            type: "raster",
            source: "dark-labels-src",
            paint: { "raster-opacity": 0.78 },
          },
          {
            id: "aoi-outline",
            type: "line",
            source: "city-aoi",
            paint: {
              "line-color": "#f5c527",
              "line-width": 1.4,
              "line-dasharray": [4, 3],
              "line-opacity": 0.85,
            },
          },
          {
            id: "hotspots-fill",
            type: "fill",
            source: "b0-hotspots",
            paint: {
              "fill-color": [
                "case",
                ["==", ["get", "class"], "subsidence_los"],
                "#ef4444",
                "#38bdf8",
              ],
              "fill-opacity": 0.04,
            },
          },
          {
            id: "hotspots-outline",
            type: "line",
            source: "b0-hotspots",
            paint: {
              "line-color": [
                "case",
                ["==", ["get", "class"], "subsidence_los"],
                "#f87171",
                "#38bdf8",
              ],
              "line-width": 1.8,
              "line-opacity": 0.95,
            },
          },
          {
            id: "literature-layer",
            type: "circle",
            source: "literature-anchors",
            layout: { visibility: "none" },
            paint: {
              "circle-radius": 6,
              "circle-color": "rgba(18,19,17,0.7)",
              "circle-stroke-color": "#f59e0b",
              "circle-stroke-width": 2,
            },
          },
          {
            id: "reference-point-layer",
            type: "circle",
            source: "reference-point",
            paint: {
              "circle-radius": 7.5,
              "circle-color": "#f5c527",
              "circle-stroke-color": "#ffffff",
              "circle-stroke-width": 2,
            },
          },
        ],
      },
      center: [activeCity.centerLatLon[1], activeCity.centerLatLon[0]],
      zoom: activeCity.zoom,
      attributionControl: false,
    });

    map.addControl(new maplibregl.ScaleControl({ maxWidth: 110, unit: "metric" }), "bottom-left");

    map.on("load", () => {
      syncMapLayers(map, latestStateRef.current.layers, latestStateRef.current.selectedCityId);
    });

    map.on("error", (e) => {
      if ((e as { sourceId?: string }).sourceId === "dark-basemap-src") {
        setBasemapFallback(true);
        onBasemapStatusChange?.(true);
      }
    });

    map.on("mousemove", (e) => {
      setCursorCoords({ lat: e.lngLat.lat, lon: e.lngLat.lng });
    });

    map.on("click", "hotspots-fill", (e) => {
      const feature = e.features?.[0];
      if (!feature) return;
      const p = feature.properties;
      const isNeg = p?.class === "subsidence_los";
      new maplibregl.Popup({ offset: 12 })
        .setLngLat(e.lngLat)
        .setHTML(
          `<div style="font-size:12px;max-width:270px;">
            <div style="font-weight:700;color:${isNeg ? "#fca5a5" : "#7dd3fc"};margin-bottom:3px;">
              Derived LOS Hotspot ${p?.hotspot_id ?? ""}
            </div>
            <div style="font-family:monospace;font-size:11px;color:#f6f6f2;margin-bottom:6px;">
              ${isNeg ? "Moving away (negative LOS)" : "Moving toward (positive LOS)"}
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:3px 10px;font-family:monospace;font-size:11px;color:#d6d8cf;">
              <span>Peak LOS:</span><span style="text-align:right;color:#fff;">${p?.peak_vel_mmyr} mm/yr</span>
              <span>Median / Mean:</span><span style="text-align:right;">${p?.median_vel_mmyr} / ${p?.mean_vel_mmyr}</span>
              <span>Median Uncert:</span><span style="text-align:right;">+/-${p?.median_std_mmyr} mm/yr</span>
              <span>Valid Pixels:</span><span style="text-align:right;">${p?.pixel_count} (${p?.area_km2} km²)</span>
              <span>Temporal Coh:</span><span style="text-align:right;">${p?.median_tcoh}</span>
            </div>
            <div style="margin-top:6px;padding-top:5px;border-top:1px solid rgba(255,255,255,0.12);color:#9a9c93;font-size:10px;line-height:1.35;">
              8-connected cluster (|v| &gt; 11.47 mm/yr, >= 25 valid px). Single-track LOS rate is not automatically vertical subsidence.
            </div>
          </div>`
        )
        .addTo(map);
    });

    map.on("click", "reference-point-layer", (e) => {
      const feature = e.features?.[0];
      if (!feature || feature.geometry.type !== "Point") return;
      const p = feature.properties;
      new maplibregl.Popup({ offset: 12 })
        .setLngLat(feature.geometry.coordinates as [number, number])
        .setHTML(
          `<div style="font-size:12px;max-width:260px;">
            <div style="font-weight:600;color:#f5c527;margin-bottom:3px;">${p?.name ?? ""}</div>
            <div style="font-family:monospace;font-size:11px;color:#fff;margin-bottom:4px;">${p?.vel ?? ""} · tcoh ${p?.tcoh ?? ""}</div>
            <div style="color:#b7b9b2;font-size:11px;line-height:1.4;">${p?.note ?? ""}</div>
          </div>`
        )
        .addTo(map);
    });

    map.on("click", "literature-layer", (e) => {
      const feature = e.features?.[0];
      if (!feature || feature.geometry.type !== "Point") return;
      const p = feature.properties;
      new maplibregl.Popup({ offset: 12 })
        .setLngLat(feature.geometry.coordinates as [number, number])
        .setHTML(
          `<div style="font-size:12px;max-width:260px;">
            <div style="font-weight:600;color:#f6f6f2;margin-bottom:3px;">${p?.name ?? ""}</div>
            <div style="font-family:monospace;font-size:11px;color:#f59e0b;margin-bottom:4px;">${p?.expectedSign ?? ""}</div>
            <div style="color:#b7b9b2;font-size:11px;line-height:1.4;">${p?.note ?? ""}</div>
          </div>`
        )
        .addTo(map);
    });

    for (const lid of ["hotspots-fill", "reference-point-layer", "literature-layer"]) {
      map.on("mouseenter", lid, () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", lid, () => {
        map.getCanvas().style.cursor = "";
      });
    }

    const ro = new ResizeObserver(() => {
      map.resize();
    });
    ro.observe(container);

    mapRef.current = map;

    return () => {
      ro.disconnect();
      map.remove();
      mapRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.flyTo({
      center: [activeCity.centerLatLon[1], activeCity.centerLatLon[0]],
      zoom: activeCity.zoom,
      duration: 700,
    });
  }, [activeCity]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    try {
      syncMapLayers(map, layers, selectedCityId);
    } catch {
      // Ignore pre-style readiness updates; map.on('load') applies latestStateRef.
    }
  }, [layers, selectedCityId]);

  function handleResetView() {
    mapRef.current?.flyTo({
      center: [activeCity.centerLatLon[1], activeCity.centerLatLon[0]],
      zoom: activeCity.zoom,
      duration: 450,
    });
  }

  function handleToggleFullscreen() {
    setFullscreen((prev) => {
      const next = !prev;
      window.setTimeout(() => mapRef.current?.resize(), 120);
      return next;
    });
  }

  return (
    <div
      ref={wrapperRef}
      className={cn(
        "relative flex h-full w-full flex-col bg-[#121311]",
        fullscreen && "fixed inset-0 z-50"
      )}
    >
      {selectedCityId !== "delhi_ncr" && (
        <div className="flex items-center gap-2 border-b border-white/[0.08] bg-[#191a17] px-5 py-2 text-xs text-[#d6d8cf]">
          <Info className="h-3.5 w-3.5 shrink-0 text-[#f5c527]" />
          <span>
            <strong>{activeCity.name}:</strong> Processed velocity GeoTIFFs are not generated yet
            (queued under <span className="font-mono">PH-08</span>). Displaying configured boundary
            extent and prior published context only.
          </span>
        </div>
      )}

      {/* Full-Viewport Map Canvas */}
      <div className="relative min-h-[520px] flex-1 w-full lg:min-h-0">
        <div ref={mapContainerRef} className="h-full w-full" />

        {/* Top-left Study Region Pill Dock */}
        <div className="absolute left-4 top-4 z-10 inline-flex items-center gap-1 rounded-full border border-white/[0.1] bg-[#191a17]/95 p-1 backdrop-blur-md">
          {cities.map((c) => {
            const active = c.cityId === selectedCityId;
            return (
              <button
                key={c.cityId}
                type="button"
                onClick={() => onSelectCity(c.cityId)}
                className={cn(
                  "rounded-full px-4 py-1.5 text-xs font-medium transition-colors",
                  active
                    ? "bg-[#f5c527] font-semibold text-[#121311]"
                    : "text-[#9a9c93] hover:text-white"
                )}
              >
                {c.cityId === "delhi_ncr"
                  ? "Delhi NCR"
                  : c.cityId === "kolkata"
                  ? "Kolkata"
                  : "Ahmedabad"}
              </button>
            );
          })}
        </div>

        {/* Top-right Circular Workstation Controls */}
        <div className="absolute right-4 top-4 z-10 flex flex-col gap-2">
          <button
            type="button"
            onClick={() => mapRef.current?.zoomIn()}
            aria-label="Zoom in map"
            className="flex h-9 w-9 items-center justify-center rounded-full border border-white/[0.12] bg-[#191a17]/95 text-[#e5e6df] backdrop-blur-md transition-colors hover:border-[#f5c527] hover:text-[#f5c527]"
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={() => mapRef.current?.zoomOut()}
            aria-label="Zoom out map"
            className="flex h-9 w-9 items-center justify-center rounded-full border border-white/[0.12] bg-[#191a17]/95 text-[#e5e6df] backdrop-blur-md transition-colors hover:border-[#f5c527] hover:text-[#f5c527]"
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleResetView}
            aria-label="Reset map center"
            className="flex h-9 w-9 items-center justify-center rounded-full border border-white/[0.12] bg-[#191a17]/95 text-[#e5e6df] backdrop-blur-md transition-colors hover:border-[#f5c527] hover:text-[#f5c527]"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleToggleFullscreen}
            aria-label={fullscreen ? "Exit map fullscreen" : "Enter map fullscreen"}
            className="flex h-9 w-9 items-center justify-center rounded-full border border-white/[0.12] bg-[#191a17]/95 text-[#e5e6df] backdrop-blur-md transition-colors hover:border-[#f5c527] hover:text-[#f5c527]"
          >
            {fullscreen ? (
              <Minimize2 className="h-3.5 w-3.5" />
            ) : (
              <Maximize2 className="h-3.5 w-3.5" />
            )}
          </button>
        </div>

        {/* Bottom-right Coordinate & Projection Telemetry */}
        <div className="pointer-events-none absolute bottom-4 right-4 z-10 flex items-center gap-2.5 rounded-full border border-white/[0.1] bg-[#191a17]/95 px-3.5 py-1.5 font-mono text-[11px] text-[#e5e6df] backdrop-blur-md">
          <Compass className="h-3.5 w-3.5 text-[#f5c527]" />
          <span className="tabular-nums">
            {cursorCoords
              ? `${cursorCoords.lat.toFixed(5)}° N, ${cursorCoords.lon.toFixed(5)}° E`
              : `${activeCity.centerLatLon[0].toFixed(4)}° N, ${activeCity.centerLatLon[1].toFixed(4)}° E`}
          </span>
          <span className="text-[#5e6058]">·</span>
          <span className="text-[#9a9c93]">{basemapFallback ? "Coord Grid" : "Dark Basemap"}</span>
        </div>
      </div>
    </div>
  );
}
