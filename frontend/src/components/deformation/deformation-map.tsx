"use client";

import { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import {
  AlertTriangle,
  Compass,
  Maximize2,
  Minimize2,
  RotateCcw,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import type { CityProfile, ResidualOffsetWindow } from "@/lib/data/types";
import { cn } from "@/lib/utils";

export interface AnchorOverlayConfig {
  pairId: string;
  bounds: [number, number, number, number];
  coordinatesQuad: [
    [number, number],
    [number, number],
    [number, number],
    [number, number],
  ];
  coherenceImageUrl: string;
  validMaskImageUrl: string;
  medianCoh: number;
  validPixels: number;
}

export interface DeformationLayerState {
  coherence: boolean;
  mask: boolean;
  demoVelocity: boolean;
  qcGrid: boolean;
  anchors: boolean;
  aoi: boolean;
  opacity: number;
}

function buildDemoVelocityDataUrl(): string {
  if (typeof document === "undefined") return "";
  const canvas = document.createElement("canvas");
  canvas.width = 240;
  canvas.height = 240;
  const ctx = canvas.getContext("2d");
  if (!ctx) return "";
  const img = ctx.createImageData(240, 240);
  // Subtle illustrative Gaussian pattern anchored strictly as DEMO ONLY (never B0 truth)
  for (let y = 0; y < 240; y++) {
    for (let x = 0; x < 240; x++) {
      const idx = (y * 240 + x) * 4;
      const nx = x / 239; // lon 77.00 -> 77.13
      const ny = 1 - y / 239; // lat 28.48 -> 28.62
      // Southern Kapashera bowl (~77.08, 28.494) & Dwarka positive lobe (~77.05, 28.58)
      const dx1 = (nx - 0.61) * 3.8;
      const dy1 = (ny - 0.1) * 3.8;
      const subs = -Math.exp(-(dx1 * dx1 + dy1 * dy1));
      const dx2 = (nx - 0.42) * 3.2;
      const dy2 = (ny - 0.68) * 3.2;
      const uplift = 0.45 * Math.exp(-(dx2 * dx2 + dy2 * dy2));
      const val = subs + uplift; // [-1, +0.45]

      if (Math.abs(val) < 0.06) {
        img.data[idx + 3] = 0;
        continue;
      }
      if (val < 0) {
        const t = Math.min(1, Math.abs(val));
        img.data[idx] = 226;
        img.data[idx + 1] = Math.round(125 * (1 - t) + 75 * t);
        img.data[idx + 2] = Math.round(80 * (1 - t) + 75 * t);
        img.data[idx + 3] = Math.round(180 * t + 35);
      } else {
        const t = Math.min(1, val * 1.4);
        img.data[idx] = 181;
        img.data[idx + 1] = 234;
        img.data[idx + 2] = 50;
        img.data[idx + 3] = Math.round(150 * t + 30);
      }
    }
  }
  ctx.putImageData(img, 0, 0);
  return canvas.toDataURL("image/png");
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

export function DeformationMap({
  cities,
  selectedCityId,
  onSelectCity,
  residualOffsets,
  anchorOverlay,
  layers,
  onBasemapStatusChange,
}: {
  cities: CityProfile[];
  selectedCityId: CityProfile["cityId"];
  onSelectCity: (id: CityProfile["cityId"]) => void;
  residualOffsets: ResidualOffsetWindow[];
  anchorOverlay: AnchorOverlayConfig;
  layers: DeformationLayerState;
  onBasemapStatusChange?: (fallbackActive: boolean) => void;
}) {
  const wrapperRef = useRef<HTMLDivElement | null>(null);
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);

  const [cursorCoords, setCursorCoords] = useState<{ lat: number; lon: number } | null>(null);
  const [fullscreen, setFullscreen] = useState(false);
  const [basemapFallback, setBasemapFallback] = useState(false);

  const activeCity = cities.find((c) => c.cityId === selectedCityId) ?? cities[0];

  useEffect(() => {
    const container = mapContainerRef.current;
    if (!container || mapRef.current) return;

    const demoUrl = buildDemoVelocityDataUrl();
    const delhiBounds = cities[0].aoiBounds;
    const delhiQuad: [[number, number], [number, number], [number, number], [number, number]] = [
      [delhiBounds[0], delhiBounds[3]],
      [delhiBounds[2], delhiBounds[3]],
      [delhiBounds[2], delhiBounds[1]],
      [delhiBounds[0], delhiBounds[1]],
    ];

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

    const qcGeoJson = {
      type: "FeatureCollection" as const,
      features: residualOffsets.map((pt) => ({
        type: "Feature" as const,
        properties: {
          accepted: pt.accepted,
          row: pt.row,
          column: pt.column,
          correlation: pt.correlation,
          azimuth_px: pt.azimuth_px,
          range_px: pt.range_px,
        },
        geometry: {
          type: "Point" as const,
          coordinates: [pt.lon, pt.lat],
        },
      })),
    };

    const anchorsGeoJson = {
      type: "FeatureCollection" as const,
      features: cities.flatMap((c) =>
        c.publishedLiterature.zones.map((z) => ({
          type: "Feature" as const,
          properties: {
            cityId: c.cityId,
            name: z.name,
            expectedSign: z.expectedSign,
            note: z.note,
            isRef: z.name.includes("Locked Reference"),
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
          "anchor-coherence": {
            type: "image",
            url: anchorOverlay.coherenceImageUrl,
            coordinates: anchorOverlay.coordinatesQuad,
          },
          "anchor-mask": {
            type: "image",
            url: anchorOverlay.validMaskImageUrl,
            coordinates: anchorOverlay.coordinatesQuad,
          },
          "demo-velocity": {
            type: "image",
            url: demoUrl,
            coordinates: delhiQuad,
          },
          "city-aoi": {
            type: "geojson",
            data: aoiGeoJson,
          },
          "qc-windows": {
            type: "geojson",
            data: qcGeoJson,
          },
          "anchor-points": {
            type: "geojson",
            data: anchorsGeoJson,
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
            id: "dark-labels",
            type: "raster",
            source: "dark-labels-src",
            paint: { "raster-opacity": 0.72 },
          },
          {
            id: "graticule-lines",
            type: "line",
            source: "graticule",
            paint: { "line-color": "#2b2c25", "line-width": 0.6, "line-opacity": 0.5 },
          },
          {
            id: "coherence-layer",
            type: "raster",
            source: "anchor-coherence",
            paint: { "raster-opacity": 0.78 },
          },
          {
            id: "mask-layer",
            type: "raster",
            source: "anchor-mask",
            layout: { visibility: "none" },
            paint: { "raster-opacity": 0.65 },
          },
          {
            id: "demo-velocity-layer",
            type: "raster",
            source: "demo-velocity",
            layout: { visibility: "none" },
            paint: { "raster-opacity": 0.78 },
          },
          {
            id: "aoi-fill",
            type: "fill",
            source: "city-aoi",
            paint: { "fill-color": "#f5c527", "fill-opacity": 0.04 },
          },
          {
            id: "aoi-outline",
            type: "line",
            source: "city-aoi",
            paint: { "line-color": "#f5c527", "line-width": 1.6 },
          },
          {
            id: "qc-points-layer",
            type: "circle",
            source: "qc-windows",
            paint: {
              "circle-radius": ["case", ["get", "accepted"], 4, 2],
              "circle-color": ["case", ["get", "accepted"], "#6ed491", "#5a5c54"],
              "circle-opacity": ["case", ["get", "accepted"], 0.88, 0.5],
              "circle-stroke-color": "#121311",
              "circle-stroke-width": 1,
            },
          },
          {
            id: "anchors-layer",
            type: "circle",
            source: "anchor-points",
            paint: {
              "circle-radius": ["case", ["get", "isRef"], 7.5, 6.5],
              "circle-color": ["case", ["get", "isRef"], "#f5c527", "#e25b4b"],
              "circle-stroke-color": "#ffffff",
              "circle-stroke-width": 1.6,
            },
          },
        ],
      },
      center: [activeCity.centerLatLon[1], activeCity.centerLatLon[0]],
      zoom: activeCity.zoom,
      attributionControl: false,
    });

    map.addControl(new maplibregl.ScaleControl({ maxWidth: 110, unit: "metric" }), "bottom-left");

    map.on("error", (e) => {
      if ((e as { sourceId?: string }).sourceId === "dark-basemap-src") {
        setBasemapFallback(true);
        onBasemapStatusChange?.(true);
      }
    });

    map.on("mousemove", (e) => {
      setCursorCoords({ lat: e.lngLat.lat, lon: e.lngLat.lng });
    });

    map.on("click", "anchors-layer", (e) => {
      const feature = e.features?.[0];
      if (!feature || feature.geometry.type !== "Point") return;
      const p = feature.properties;
      new maplibregl.Popup({ offset: 12 })
        .setLngLat(feature.geometry.coordinates as [number, number])
        .setHTML(
          `<div style="font-size:12px;max-width:250px;">
            <div style="font-weight:600;color:#f6f6f2;margin-bottom:3px;">${p?.name ?? ""}</div>
            <div style="font-family:monospace;font-size:11px;color:#f5c527;margin-bottom:4px;">${p?.expectedSign ?? ""}</div>
            <div style="color:#b7b9b2;font-size:11px;line-height:1.4;">${p?.note ?? ""}</div>
          </div>`
        )
        .addTo(map);
    });

    map.on("click", "qc-points-layer", (e) => {
      const feature = e.features?.[0];
      if (!feature || feature.geometry.type !== "Point") return;
      const p = feature.properties;
      const statusTxt = p?.accepted
        ? `Accepted match · signal score ${Number(p.correlation).toFixed(4)}<br/>shift along path: ${Number(p.azimuth_px).toFixed(4)} px · across: ${Number(p.range_px).toFixed(4)} px`
        : "Filtered out (weak signal consistency < 0.35)";
      new maplibregl.Popup({ offset: 10 })
        .setLngLat(feature.geometry.coordinates as [number, number])
        .setHTML(
          `<div style="font-size:11px;font-family:monospace;">
            <div style="color:#6ed491;font-weight:600;">Image Alignment Check Point</div>
            <div style="color:#e5e6df;margin-top:2px;">grid row=${p?.row}, col=${p?.column}</div>
            <div style="color:#9a9c93;margin-top:2px;">${statusTxt}</div>
          </div>`
        )
        .addTo(map);
    });

    map.on("mouseenter", "anchors-layer", () => {
      map.getCanvas().style.cursor = "pointer";
    });
    map.on("mouseleave", "anchors-layer", () => {
      map.getCanvas().style.cursor = "";
    });
    map.on("mouseenter", "qc-points-layer", () => {
      map.getCanvas().style.cursor = "pointer";
    });
    map.on("mouseleave", "qc-points-layer", () => {
      map.getCanvas().style.cursor = "";
    });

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
    if (!map || !map.isStyleLoaded()) return;

    const setVis = (id: string, visible: boolean) => {
      if (map.getLayer(id)) {
        map.setLayoutProperty(id, "visibility", visible ? "visible" : "none");
      }
    };

    const isDelhi = selectedCityId === "delhi_ncr";
    setVis("coherence-layer", layers.coherence && isDelhi);
    setVis("mask-layer", layers.mask && isDelhi);
    setVis("demo-velocity-layer", layers.demoVelocity && isDelhi);
    setVis("qc-points-layer", layers.qcGrid && isDelhi);
    setVis("anchors-layer", layers.anchors);
    setVis("aoi-fill", layers.aoi);
    setVis("aoi-outline", layers.aoi);

    for (const rasterId of ["coherence-layer", "mask-layer", "demo-velocity-layer"]) {
      if (map.getLayer(rasterId)) {
        map.setPaintProperty(rasterId, "raster-opacity", layers.opacity);
      }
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
      {/* Demo Velocity Alert Strip */}
      {layers.demoVelocity && selectedCityId === "delhi_ncr" && (
        <div className="flex items-center gap-2 border-b border-[#f5c527]/30 bg-[#272210] px-5 py-2 text-xs text-[#f3e4b2]">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-[#f5c527]" />
          <span>
            <strong className="font-semibold text-white">
              Illustrative Demo Layer Only (Not Final Measurement):
            </strong>{" "}
            Smooth sample overlay aligned with <span className="italic">Garg et al. (2022)</span>{" "}
            zones. The actual 61-date baseline map (<span className="font-mono">934,462 points</span>
            , peak rate <span className="font-mono">-87.26 mm/yr</span> along the radar beam) and
            groundwater comparison are shown in the Overview figures.
          </span>
        </div>
      )}

      {/* Full-Viewport Map Canvas */}
      <div className="relative min-h-[500px] flex-1 w-full lg:min-h-0">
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

        {/* Top-right Circular Workstation Controls (Dribbble Slide 3 circular aesthetic) */}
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
