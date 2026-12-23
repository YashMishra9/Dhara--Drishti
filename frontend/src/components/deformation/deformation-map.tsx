"use client";
import {
  releaseFor,
  checkedJson,
  supplement,
  nativeRoot,
} from "@/lib/data/releases";

import { useEffect, useMemo, useRef, useState } from "react";
import { displayLayer } from "./native-display";
import { MapLab } from "./map-lab";
import maplibregl from "maplibre-gl";
import {
  Compass,
  Info,
  Maximize2,
  Minimize2,
  RotateCcw,
  Search,
  X,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import type { CityProfile, DelhiB0RasterMeta } from "@/lib/data/types";
import type { SelectedAreaData } from "./area-inspector-panel";
import { cn } from "@/lib/utils";

export interface DeformationLayerState {
  velocity: boolean;
  uncertainty: boolean;
  temporalCoherence: boolean;
  mask: boolean;
  districts: boolean;
  wards: boolean;
  transitCorridors: boolean;
  hotspots: boolean;
  referencePoint: boolean;
  aoi: boolean;
  literatureAnchors: boolean;
  opacity: number;
}

interface LocalityEntry {
  id: string;
  name: string;
  subtitle: string;
  kind: "district" | "ward" | "hotspot" | "landmark";
  center: [number, number];
  bbox: [number, number, number, number];
  valid_px: number;
  median_vel_mmyr: number | null;
  peak_neg_mmyr: number | null;
  median_std_mmyr: number | null;
  timeseries_key: string | null;
}

interface TimeseriesRecord {
  id?: string;
  label?: string;
  valid_px: number;
  median_vel_mmyr: number;
  mean_vel_mmyr: number;
  p10_vel_mmyr?: number;
  p90_vel_mmyr?: number;
  peak_neg_mmyr?: number;
  peak_pos_mmyr?: number;
  median_std_mmyr: number;
  median_tcoh?: number;
  trend_class?: string;
  slope_2021_mmyr?: number;
  slope_2022_mmyr?: number;
  r2_linear?: number;
  series_mean_mm: number[];
  series_p25_mm?: number[];
  series_p75_mm?: number[];
  centroid?: [number, number];
}

interface TimeseriesDataset {
  dates: string[];
  bperp_m: number[];
  reference_point: TimeseriesRecord;
  hotspots: Record<string, TimeseriesRecord>;
  districts: Record<string, TimeseriesRecord>;
  wards: Record<string, TimeseriesRecord>;
}

type GridCellTuple = [
  number,
  number,
  number,
  number,
  number,
  number,
  number,
  number,
  number,
  number,
  number,
  string,
  number[],
];

export interface GridStatsDataset {
  cell_size_approx_m: number;
  radius_hint_m: number;
  dates: string[];
  series_scale: number;
  cells: GridCellTuple[];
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
  selectedCityId: CityProfile["cityId"],
) {
  const setVis = (id: string, visible: boolean) => {
    if (map.getLayer(id)) {
      map.setLayoutProperty(id, "visibility", visible ? "visible" : "none");
    }
  };

  const published = !!releaseFor(selectedCityId);
  const isDelhi = selectedCityId === "delhi_ncr";
  setVis("districts-outline", layers.districts && isDelhi);
  setVis("wards-outline", layers.wards && isDelhi);
  setVis("infra-corridors-layer", layers.transitCorridors && isDelhi);
  setVis("hotspots-fill", layers.hotspots && published);
  setVis("hotspots-outline", layers.hotspots && published);
  setVis("reference-point-layer", layers.referencePoint && published);
  setVis("selection-pin-layer", published);
  setVis("literature-layer", layers.literatureAnchors);
  setVis("aoi-outline", layers.aoi);
}

export function DeformationMap({
  cities,
  selectedCityId,

  delhiB0Raster,
  layers,
  setLayers,
  onBasemapStatusChange,
  selectedArea,
  onSelectArea,
  quickJumpRequest,
}: {
  cities: CityProfile[];
  selectedCityId: CityProfile["cityId"];

  delhiB0Raster: DelhiB0RasterMeta;
  layers: DeformationLayerState;
  setLayers: React.Dispatch<React.SetStateAction<DeformationLayerState>>;
  onBasemapStatusChange?: (fallbackActive: boolean) => void;
  selectedArea?: SelectedAreaData | null;
  onSelectArea?: (area: SelectedAreaData) => void;
  quickJumpRequest?: { id: string; seq: number } | null;
}) {
  const [ready, loaded] = useState<maplibregl.Map | null>(null);
  const [historyOn, setHistory] = useState(false);
  const [graphite, setGraphite] = useState(true);
  useEffect(() => {
    setHistory(false);
  }, [
    layers.mask,
    layers.velocity,
    layers.uncertainty,
    layers.temporalCoherence,
  ]);

  const selectedAreaRef = useRef(selectedArea);
  selectedAreaRef.current = selectedArea;
  const [archiveReady, setArchiveReady] = useState(false);
  const [restoreArea, setRestoreArea] = useState<string | null>(null);
  const [timeline, setTimeline] = useState<GridStatsDataset | null>(null);
  const [overview, setOverview] = useState(true);
  const [legend, setLegend] = useState("");
  const wrapperRef = useRef<HTMLDivElement | null>(null);
  const release = releaseFor(selectedCityId);
  const mapContainerRef = useRef<HTMLDivElement | null>(null);
  const display = useRef<ReturnType<typeof displayLayer> | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const latestStateRef = useRef({ layers, selectedCityId });
  latestStateRef.current = { layers, selectedCityId };

  const coordsRef = useRef<HTMLSpanElement>(null);
  // Pointer motion should update one readout without re-rendering the map controls.
  function showCoords(point: maplibregl.LngLat) {
    const { lat, lng } = point.wrap();
    if (coordsRef.current)
      coordsRef.current.textContent = `${Math.abs(lat).toFixed(4)}°${lat < 0 ? "S" : "N"}, ${Math.abs(lng).toFixed(4)}°${lng < 0 ? "W" : "E"}`;
  }
  useEffect(() => setLegend(""), [layers]);
  const [lookupFailed, setLookupFailed] = useState(false);
  const [retry, setRetry] = useState(0);
  const [layerError, setLayerError] = useState(false);
  const [mapFailed, setMapFailed] = useState(false);
  const [fullscreen, setFullscreen] = useState(false);
  useEffect(() => {
    if (!fullscreen) return;
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape") setFullscreen(false);
    };
    window.addEventListener("keydown", escape);
    return () => window.removeEventListener("keydown", escape);
  }, [fullscreen]);
  const [basemapFallback, setBasemapFallback] = useState(false);

  const [localities, setLocalities] = useState<LocalityEntry[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchOpen, setSearchOpen] = useState(false);
  const tsRef = useRef<TimeseriesDataset | null>(null);
  const gridRef = useRef<GridStatsDataset | null>(null);
  const onSelectAreaRef = useRef(onSelectArea);
  onSelectAreaRef.current = onSelectArea;

  function selectBlock(clickLon: number, clickLat: number) {
    const grid = gridRef.current;
    const ts = tsRef.current;
    if (!grid || !onSelectAreaRef.current) return;

    let bestCell: GridCellTuple | null = null;
    // Limit point lookup to the published grid search radius, in metres.
    let bestDistSq = grid.radius_hint_m ** 2;
    for (const cell of grid.cells) {
      const dLon =
        (cell[0] - clickLon) * 111195 * Math.cos((clickLat * Math.PI) / 180);
      const dLat = (cell[1] - clickLat) * 111195;
      const d2 = dLon * dLon + dLat * dLat;
      if (d2 < bestDistSq || (!bestCell && d2 === bestDistSq)) {
        bestDistSq = d2;
        bestCell = cell;
      }
    }

    if (!bestCell) {
      onSelectAreaRef.current({
        id: `EMPTY_${clickLat.toFixed(3)}_${clickLon.toFixed(3)}`,
        title: `No measurement available (${clickLat.toFixed(4)}°N, ${clickLon.toFixed(4)}°E)`,
        subtitle: "Outside the available grid or in a masked area.",
        coverageNote: `No valid grid centre within ${grid.radius_hint_m} m of the selected location.`,
        kind: "empty_nodata",
        lon: clickLon,
        lat: clickLat,
        validPx: 0,
        medianVelMmyr: null,
        meanVelMmyr: null,
        medianStdMmyr: null,
      });
      return;
    }

    const [
      lon,
      lat,
      valid_px,
      medVel,
      meanVel,
      p10,
      p90,
      peakNeg,
      peakPos,
      medStd,
      medTcoh,
      tclass,
      seriesTenths,
    ] = bestCell;
    onSelectAreaRef.current({
      id: `CELL_${lat.toFixed(4)}_${lon.toFixed(4)}`,
      title: `Nearest grid summary (~${grid.cell_size_approx_m} m block · ${lat.toFixed(4)}°N, ${lon.toFixed(4)}°E)`,
      subtitle: `Spatial average over ${valid_px} valid B0 pixels (~${grid.cell_size_approx_m} m window) — avoids single-pixel radar noise.`,
      kind: "grid_cell",
      lon,
      lat,
      validPx: valid_px,
      medianVelMmyr: medVel,
      meanVelMmyr: meanVel,
      p10VelMmyr: p10,
      p90VelMmyr: p90,
      peakNegMmyr: peakNeg,
      peakPosMmyr: peakPos,
      medianStdMmyr: medStd,
      medianTcoh: medTcoh,
      trendClass: tclass,
      dates: grid.dates,
      bperp: ts?.bperp_m,
      seriesMeanMm: seriesTenths.map((x) =>
        x == null ? NaN : Number((x * grid.series_scale).toFixed(1)),
      ),
    });
  }
  const activeCity =
    cities.find((c) => c.cityId === selectedCityId) ?? cities[0];

  useEffect(() => {
    const controller = new AbortController();
    setLookupFailed(false);
    // Independent reads keep area inspection usable if a different archive stalls.
    async function load<T>(path: string, apply: (value: T) => void) {
      try {
        const asset = supplement(release, path);
        const res = await fetch(
          asset && release
            ? nativeRoot(release) + path + "?sha256=" + asset.sha256
            : "/data/" + path + ".json",
          {
            signal: controller.signal,
            cache: asset && !retry ? "force-cache" : "default",
          },
        );
        if (!res.ok) throw Error(path);
        const value: T = await checkedJson(res, asset?.sha256);
        if (!controller.signal.aborted) apply(value);
      } catch {
        if (!controller.signal.aborted) setLookupFailed(true);
      }
    }
    if (selectedCityId === "delhi_ncr") {
      void load<TimeseriesDataset>("delhi_b0_timeseries", (tsJson) => {
        if (!tsJson?.hotspots?.["NEG-01"])
          throw Error("Incomplete time series");
        tsRef.current = tsJson;
        setArchiveReady(true);
        if (retry && selectedAreaRef.current) return;
        if (tsJson?.hotspots?.["NEG-01"] && onSelectAreaRef.current) {
          const hs = tsJson.hotspots["NEG-01"];
          onSelectAreaRef.current({
            id: "NEG-01",
            title: "Kapashera–Bijwasan Corridor (Hotspot NEG-01)",
            subtitle: `Derived 8-connected negative-LOS cluster · ${hs.valid_px.toLocaleString("en-US")} masked pixels`,
            kind: "hotspot",
            lon: hs.centroid?.[0] ?? 77.068,
            lat: hs.centroid?.[1] ?? 28.526,
            validPx: hs.valid_px,
            medianVelMmyr: hs.median_vel_mmyr,
            meanVelMmyr: hs.mean_vel_mmyr,
            p10VelMmyr: hs.p10_vel_mmyr,
            p90VelMmyr: hs.p90_vel_mmyr,
            peakNegMmyr: hs.peak_neg_mmyr,
            peakPosMmyr: hs.peak_pos_mmyr,
            medianStdMmyr: hs.median_std_mmyr,
            medianTcoh: hs.median_tcoh,
            trendClass: hs.trend_class,
            slope2021: hs.slope_2021_mmyr,
            slope2022: hs.slope_2022_mmyr,
            r2Linear: hs.r2_linear,
            dates: tsJson.dates,
            bperp: tsJson.bperp_m,
            seriesMeanMm: hs.series_mean_mm,
            seriesP25Mm: hs.series_p25_mm,
            seriesP75Mm: hs.series_p75_mm,
          });
        }
      });
      void load<LocalityEntry[]>("delhi_ncr_localities", setLocalities);
    }
    if (
      release &&
      (selectedCityId === "delhi_ncr" || supplement(release, "grid.json"))
    )
      void load<GridStatsDataset>(
        selectedCityId === "delhi_ncr" ? "delhi_b0_grid_stats" : "grid.json",
        (rawGrid) => {
          const gridJson =
            rawGrid?.dates?.length === release.meta.epoch_count &&
            rawGrid.series_scale === 0.1 &&
            rawGrid.dates.every((v, i) =>
              release.dates
                ? v === release.dates[i]
                : Date.parse(v) === Date.UTC(2021, 0, 3) + i * 12 * 86400000,
            ) &&
            rawGrid.cells?.length &&
            rawGrid.cells.every(
              (c) =>
                Number.isFinite(c[0]) &&
                Number.isFinite(c[1]) &&
                c[12]?.length === release.meta.epoch_count &&
                c[12].every((v) => Number.isFinite(v) || v === null),
            )
              ? rawGrid
              : null;

          if (!gridJson) throw Error("Incomplete history");
          gridRef.current = gridJson;
          setTimeline(gridJson);
        },
      );
    return () => controller.abort();
  }, [retry, selectedCityId, release]);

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
      features: !release
        ? []
        : [
            {
              type: "Feature" as const,
              properties:
                selectedCityId !== "delhi_ncr"
                  ? {
                      name: "Reference point",
                      vel: "Relative LOS",
                      tcoh: "See native measurement",
                      note: release.meta.reference_latlon.join(", "),
                    }
                  : {
                      name: "Locked Reference Point (Stable Scatterer)",
                      vel: "-0.24 mm/yr",
                      tcoh: "0.986",
                      note: "All Delhi B0 LOS velocities are relative to this 230/230 connected urban scatterer at [28.61864°N, 77.03276°E].",
                    },
              geometry: {
                type: "Point" as const,
                coordinates: [
                  delhiB0Raster.reference_latlon[1],
                  delhiB0Raster.reference_latlon[0],
                ],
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
          })),
      ),
    };

    const tileUrl =
      process.env.NEXT_PUBLIC_BASEMAP_TILE_URL ||
      "https://services.arcgisonline.com/arcgis/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}";
    const labelTileUrl =
      "https://services.arcgisonline.com/arcgis/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}";

    let map: maplibregl.Map;
    try {
      map = new maplibregl.Map({
        container,

        style: {
          version: 8,
          glyphs: "https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf",
          sources: {
            "dark-basemap-src": {
              type: "raster",
              tiles: [tileUrl],
              maxzoom: process.env.NEXT_PUBLIC_BASEMAP_TILE_URL ? 22 : 16,
              tileSize: 256,
              attribution: "&copy; Esri, HERE, Garmin, OpenStreetMap",
            },
            "dark-labels-src": {
              type: "raster",
              tiles: [labelTileUrl],
              maxzoom: 16,
              tileSize: 256,
            },
            graticule: {
              type: "geojson",
              data: buildGraticuleGeoJson(),
            },
            "b0-hotspots": {
              type: "geojson",
              data: { type: "FeatureCollection", features: [] },
              tolerance: 0,
              maxzoom: 22,
            },
            "districts-src": {
              type: "geojson",
              data:
                selectedCityId === "delhi_ncr"
                  ? "/data/delhi_ncr_districts.geojson"
                  : { type: "FeatureCollection", features: [] },
            },
            "wards-src": {
              type: "geojson",
              data:
                selectedCityId === "delhi_ncr"
                  ? "/data/delhi_ncr_wards.geojson"
                  : { type: "FeatureCollection", features: [] },
            },
            "infra-corridors-src": {
              type: "geojson",
              data:
                selectedCityId === "delhi_ncr"
                  ? "/data/delhi_infra_proximity.geojson"
                  : { type: "FeatureCollection", features: [] },
            },
            "selection-pin": {
              type: "geojson",
              data: { type: "FeatureCollection", features: [] },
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
              paint: {
                "line-color": "#2b2c25",
                "line-width": 0.6,
                "line-opacity": 0.45,
              },
            },
            {
              id: "dark-labels",
              type: "raster",
              source: "dark-labels-src",
              paint: { "raster-opacity": 1 },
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
              id: "districts-outline",
              type: "line",
              source: "districts-src",
              paint: {
                "line-color": "#cbd5e1",
                "line-width": 1.15,
                "line-dasharray": [3, 2],
                "line-opacity": 0.48,
              },
            },
            {
              id: "wards-outline",
              type: "line",
              source: "wards-src",
              layout: { visibility: "none" },
              paint: {
                "line-color": "#94a3b8",
                "line-width": 0.75,
                "line-opacity": 0.35,
              },
            },
            {
              id: "infra-corridors-layer",
              type: "line",
              source: "infra-corridors-src",
              layout: {
                visibility: "none",
                "line-cap": "round",
                "line-join": "round",
              },
              paint: {
                "line-color": ["coalesce", ["get", "colour"], "#38bdf8"],
                "line-width": 2.4,
                "line-opacity": 0.9,
              },
            },
            {
              id: "selection-pin-layer",
              type: "circle",
              source: "selection-pin",
              paint: {
                "circle-radius": 7.5,
                "circle-color": "#ffffff",
                "circle-stroke-color": "#f5c527",
                "circle-stroke-width": 3,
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
    } catch {
      setMapFailed(true);
      return;
    }

    map.addControl(
      new maplibregl.ScaleControl({ maxWidth: 110, unit: "metric" }),
      "bottom-left",
    );

    map.once("style.load", () => {
      if (release) {
        display.current = displayLayer(map, () => setLayerError(true), release);
        map.addLayer(display.current.layer, "dark-labels");
        if (delhiB0Raster.overlay_urls.hotspotsGeojson)
          void display.current.outlines(
            delhiB0Raster.overlay_urls.hotspotsGeojson,
          );
      }
      loaded(map);
      syncMapLayers(
        map,
        latestStateRef.current.layers,
        latestStateRef.current.selectedCityId,
      );
    });

    map.on("error", (e) => {
      const id = (e as { sourceId?: string }).sourceId;
      if (id === "dark-basemap-src" || id === "dark-labels-src") {
        setBasemapFallback(true);
        onBasemapStatusChange?.(true);
      } else if (id && !id.startsWith("context-")) setLayerError(true);
    });

    function updateScale() {
      const centre = maplibregl.MercatorCoordinate.fromLngLat(map.getCenter());
      const width =
        centre.meterInMercatorCoordinateUnits() *
        delhiB0Raster.posting_m *
        512 *
        2 ** map.getZoom() *
        map.getPixelRatio();
      setOverview(width < 1);
    }
    updateScale();
    map.on("zoom", updateScale);
    map.on("resize", updateScale);
    map.on("moveend", () => showCoords(map.getCenter()));
    map.on("mousemove", (e) => {
      showCoords(e.lngLat);
    });

    map.on("click", "hotspots-fill", (e) => {
      if (map.getCanvas().dataset.tool) return;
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
            <div style="font-family:monospace;font-size:11px;color:var(--ink);margin-bottom:6px;">
              ${isNeg ? "Moving away (negative LOS)" : "Moving toward (positive LOS)"}
            </div>
            <div style="display:grid;grid-template-columns:1fr 1fr;gap:3px 10px;font-family:monospace;font-size:11px;color:var(--soft);">
              <span>Peak LOS:</span><span style="text-align:right;color:#fff;">${p?.peak_vel_mmyr} mm/yr</span>
              <span>Median / Mean:</span><span style="text-align:right;">${p?.median_vel_mmyr} / ${p?.mean_vel_mmyr}</span>
              <span>Median Uncert:</span><span style="text-align:right;">+/-${p?.median_std_mmyr} mm/yr</span>
              <span>Valid Pixels:</span><span style="text-align:right;">${p?.pixel_count} (${p?.area_km2} km²)</span>
              <span>Temporal Coh:</span><span style="text-align:right;">${p?.median_tcoh}</span>
            </div>
            <div style="margin-top:6px;padding-top:5px;border-top:1px solid var(--edge);color:var(--muted);font-size:10px;line-height:1.35;">
              8-connected cluster (|v| &gt; 11.47 mm/yr, >= 25 valid px). Single-track LOS rate is not automatically vertical subsidence.
            </div>
          </div>`,
        )
        .addTo(map);

      const hid = String(p?.hotspot_id ?? "");
      const ts = tsRef.current;
      const hs = ts?.hotspots?.[hid];
      if (hs && ts && onSelectAreaRef.current) {
        onSelectAreaRef.current({
          id: hid,
          title: hs.label ?? `Derived LOS Hotspot ${hid}`,
          subtitle: `Derived 8-connected cluster · ${hs.valid_px.toLocaleString("en-US")} masked pixels (${p?.area_km2 ?? ""} km²)`,
          kind: "hotspot",
          lon: e.lngLat.lng,
          lat: e.lngLat.lat,
          validPx: hs.valid_px,
          medianVelMmyr: hs.median_vel_mmyr,
          meanVelMmyr: hs.mean_vel_mmyr,
          p10VelMmyr: hs.p10_vel_mmyr,
          p90VelMmyr: hs.p90_vel_mmyr,
          peakNegMmyr: hs.peak_neg_mmyr,
          peakPosMmyr: hs.peak_pos_mmyr,
          medianStdMmyr: hs.median_std_mmyr,
          medianTcoh: hs.median_tcoh,
          trendClass: hs.trend_class,
          slope2021: hs.slope_2021_mmyr,
          slope2022: hs.slope_2022_mmyr,
          r2Linear: hs.r2_linear,
          dates: ts.dates,
          bperp: ts.bperp_m,
          seriesMeanMm: hs.series_mean_mm,
          seriesP25Mm: hs.series_p25_mm,
          seriesP75Mm: hs.series_p75_mm,
        });
      }
    });

    map.on("click", (e) => {
      if (map.getCanvas().dataset.tool) return;
      showCoords(e.lngLat);
      if (!releaseFor(latestStateRef.current.selectedCityId)) return;
      const hits = map.queryRenderedFeatures(e.point, {
        layers: [
          "hotspots-fill",
          "reference-point-layer",
          "literature-layer",
          "infra-corridors-layer",
        ].filter((lid) => Boolean(map.getLayer(lid))),
      });
      if (hits.length > 0) return;

      selectBlock(e.lngLat.wrap().lng, e.lngLat.lat);
    });

    map.on("click", "reference-point-layer", (e) => {
      if (map.getCanvas().dataset.tool) return;
      const feature = e.features?.[0];
      if (!feature || feature.geometry.type !== "Point") return;
      const p = feature.properties;
      new maplibregl.Popup({ offset: 12 })
        .setLngLat(feature.geometry.coordinates as [number, number])
        .setHTML(
          `<div style="font-size:12px;max-width:260px;">
            <div style="font-weight:600;color:var(--accent);margin-bottom:3px;">${p?.name ?? ""}</div>
            <div style="font-family:monospace;font-size:11px;color:#fff;margin-bottom:4px;">${p?.vel ?? ""} · tcoh ${p?.tcoh ?? ""}</div>
            <div style="color:var(--soft);font-size:11px;line-height:1.4;">${p?.note ?? ""}</div>
          </div>`,
        )
        .addTo(map);
    });

    map.on("click", "literature-layer", (e) => {
      if (map.getCanvas().dataset.tool) return;
      const feature = e.features?.[0];
      if (!feature || feature.geometry.type !== "Point") return;
      const p = feature.properties;
      new maplibregl.Popup({ offset: 12 })
        .setLngLat(feature.geometry.coordinates as [number, number])
        .setHTML(
          `<div style="font-size:12px;max-width:260px;">
            <div style="font-weight:600;color:var(--ink);margin-bottom:3px;">${p?.name ?? ""}</div>
            <div style="font-family:monospace;font-size:11px;color:var(--amber);margin-bottom:4px;">${p?.expectedSign ?? ""}</div>
            <div style="color:var(--soft);font-size:11px;line-height:1.4;">${p?.note ?? ""}</div>
          </div>`,
        )
        .addTo(map);
    });

    map.on("click", "infra-corridors-layer", (e) => {
      if (map.getCanvas().dataset.tool) return;
      const feature = e.features?.[0];
      if (!feature) return;
      const p = feature.properties;
      new maplibregl.Popup({ offset: 12 })
        .setLngLat(e.lngLat)
        .setHTML(
          `<div style="font-size:12px;max-width:280px;">
            <div style="font-weight:700;color:var(--ink);margin-bottom:2px;">${p?.name ?? "Transit Corridor"}</div>
            <div style="font-family:monospace;font-size:11px;color:var(--accent);margin-bottom:6px;">
              ${p?.network ?? ""} · ${p?.corridor_type ?? "rail"} (${p?.length_km ?? "—"} km clipped)
            </div>
            <div style="display:grid;grid-template-columns:1fr auto;gap:3px 10px;font-family:monospace;font-size:11px;color:var(--soft);">
              <span>Nearest B0 hotspot:</span><span style="color:var(--ink);">${p?.nearest_hotspot_id ?? "None ≤1 km"} (${p?.min_hotspot_distance_m ?? "—"} m)</span>
              <span>Neg-LOS ≤250 / 500 / 1000 m:</span><span style="color:var(--ink);">${p?.subsidence_within_250m ?? 0} / ${p?.subsidence_within_500m ?? 0} / ${p?.subsidence_within_1000m ?? 0}</span>
            </div>
            <div style="margin-top:6px;padding-top:5px;border-top:1px solid var(--edge);color:var(--muted);font-size:10px;line-height:1.35;">
              Geographic proximity screening only (OpenStreetMap ODbL-1.0). Not a building or rail safety evaluation.
            </div>
          </div>`,
        )
        .addTo(map);
    });

    for (const lid of [
      "hotspots-fill",
      "reference-point-layer",
      "literature-layer",
      "infra-corridors-layer",
    ]) {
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
      display.current = null;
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
    const band =
      !release || (historyOn && timeline)
        ? null
        : layers.mask
          ? "mask"
          : layers.temporalCoherence
            ? "temporalCoherence"
            : layers.uncertainty
              ? "uncertainty"
              : layers.velocity
                ? "velocity"
                : null;
    void display.current?.select(band, layers.opacity);
    try {
      syncMapLayers(
        map,
        historyOn && timeline
          ? {
              ...layers,
              hotspots: false,
              velocity: false,
              uncertainty: false,
              mask: false,
              temporalCoherence: false,
            }
          : layers,
        selectedCityId,
      );
    } catch {
      // Ignore pre-style readiness updates; map.on('load') applies latestStateRef.
    }
  }, [release, layers, selectedCityId, historyOn, timeline, ready]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    const src = map.getSource("selection-pin") as
      maplibregl.GeoJSONSource | undefined;
    if (!src) return;
    if (!selectedArea || !release) {
      src.setData({ type: "FeatureCollection", features: [] });
      return;
    }
    src.setData({
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          properties: { id: selectedArea.id },
          geometry: {
            type: "Point",
            coordinates: [selectedArea.lon, selectedArea.lat],
          },
        },
      ],
    });
  }, [selectedArea, selectedCityId, ready, release]);

  const selectTimeseriesKey = (
    tsKey: string,
    overrideTitle?: string,
    overrideSubtitle?: string,
    center?: [number, number],
    bbox?: [number, number, number, number],
    kindOverride?: SelectedAreaData["kind"],
  ) => {
    const ts = tsRef.current;
    const map = mapRef.current;
    if (map && bbox) {
      map.fitBounds(
        [
          [bbox[0], bbox[1]],
          [bbox[2], bbox[3]],
        ],
        { padding: 70, maxZoom: 13.5, duration: 700 },
      );
    } else if (map && center) {
      map.flyTo({ center, zoom: 12.6, duration: 700 });
    }

    if (!ts || !onSelectAreaRef.current) return;
    let rec: TimeseriesRecord | undefined;
    let kind: SelectedAreaData["kind"] = kindOverride ?? "hotspot";
    if (tsKey === "REF_POINT") {
      rec = ts.reference_point;
      kind = "landmark";
    } else if (ts.hotspots[tsKey]) {
      rec = ts.hotspots[tsKey];
      kind = "hotspot";
    } else if (ts.districts[tsKey]) {
      rec = ts.districts[tsKey];
      kind = "district";
    } else if (ts.wards[tsKey]) {
      rec = ts.wards[tsKey];
      kind = "ward";
    }
    if (!rec) return;

    const lon =
      center?.[0] ?? rec.centroid?.[0] ?? delhiB0Raster.reference_latlon[1];
    const lat =
      center?.[1] ?? rec.centroid?.[1] ?? delhiB0Raster.reference_latlon[0];
    onSelectAreaRef.current({
      id: tsKey,
      title: overrideTitle ?? rec.label ?? tsKey,
      subtitle:
        overrideSubtitle ??
        `${rec.valid_px.toLocaleString("en-US")} masked valid B0 pixels · Sentinel-1 2021–2022`,
      kind,
      lon,
      lat,
      validPx: rec.valid_px,
      medianVelMmyr: rec.median_vel_mmyr,
      meanVelMmyr: rec.mean_vel_mmyr,
      p10VelMmyr: rec.p10_vel_mmyr,
      p90VelMmyr: rec.p90_vel_mmyr,
      peakNegMmyr: rec.peak_neg_mmyr,
      peakPosMmyr: rec.peak_pos_mmyr,
      medianStdMmyr: rec.median_std_mmyr,
      medianTcoh: rec.median_tcoh,
      trendClass: rec.trend_class,
      slope2021: rec.slope_2021_mmyr,
      slope2022: rec.slope_2022_mmyr,
      r2Linear: rec.r2_linear,
      dates: ts.dates,
      bperp: ts.bperp_m,
      seriesMeanMm: rec.series_mean_mm,
      seriesP25Mm: rec.series_p25_mm,
      seriesP75Mm: rec.series_p75_mm,
    });
  };

  useEffect(() => {
    if (!quickJumpRequest) return;
    const match = localities.find(
      (l) =>
        l.id === quickJumpRequest.id ||
        l.timeseries_key === quickJumpRequest.id,
    );
    if (match && match.timeseries_key) {
      selectTimeseriesKey(
        match.timeseries_key,
        match.name,
        match.subtitle,
        match.center,
        match.bbox,
        match.kind === "district"
          ? "district"
          : match.kind === "ward"
            ? "ward"
            : match.kind === "hotspot"
              ? "hotspot"
              : "landmark",
      );
    } else if (quickJumpRequest.id === "REF_POINT") {
      selectTimeseriesKey(
        "REF_POINT",
        "Locked B0 Reference Point (NW Dwarka)",
        "Stable 230/230 urban scatterer anchor (-0.24 mm/yr)",
        [delhiB0Raster.reference_latlon[1], delhiB0Raster.reference_latlon[0]],
        undefined,
        "landmark",
      );
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [quickJumpRequest]);

  useEffect(() => {
    if (
      !timeline ||
      !restoreArea ||
      (selectedCityId === "delhi_ncr" && !archiveReady)
    )
      return;
    const cell = timeline.cells.find(
      ([lon, lat]) =>
        restoreArea === "CELL_" + lat.toFixed(4) + "_" + lon.toFixed(4),
    );
    const ts = tsRef.current;
    if (cell) selectBlock(cell[0], cell[1]);
    else if (
      ts &&
      (restoreArea === "REF_POINT" ||
        [ts.hotspots, ts.wards, ts.districts].some((group) =>
          Object.prototype.hasOwnProperty.call(group, restoreArea),
        ))
    )
      selectTimeseriesKey(restoreArea);
    setRestoreArea(null);
    // Only resolve known IDs against the local archive, never user-supplied values.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [timeline, restoreArea, selectedCityId, archiveReady]);

  const initialQueryHandledRef = useRef(false);
  useEffect(() => {
    if (
      initialQueryHandledRef.current ||
      !ready ||
      !archiveReady ||
      !timeline ||
      !localities.length ||
      selectedCityId !== "delhi_ncr"
    ) {
      return;
    }
    const qParam = new URLSearchParams(window.location.search).get("q")?.trim();
    if (!qParam) {
      initialQueryHandledRef.current = true;
      return;
    }
    initialQueryHandledRef.current = true;
    setSearchQuery(qParam);
    const coord =
      /^\s*([+-]?\d+(?:\.\d+)?)\s*[,\s]\s*([+-]?\d+(?:\.\d+)?)\s*$/.exec(
        qParam,
      );
    if (coord) {
      const lat = Number(coord[1]);
      const lon = Number(coord[2]);
      if (
        Number.isFinite(lat) &&
        Number.isFinite(lon) &&
        Math.abs(lat) <= 85 &&
        Math.abs(lon) <= 180
      ) {
        mapRef.current?.flyTo({
          center: [lon, lat],
          zoom: 13.5,
          duration: 700,
        });
        selectBlock(lon, lat);
        return;
      }
    }
    const ql = qParam.toLowerCase();
    const match =
      localities.find((l) => l.id.toLowerCase() === ql) ??
      localities.find((l) => l.name.toLowerCase().includes(ql));
    if (match && match.timeseries_key) {
      selectTimeseriesKey(
        match.timeseries_key,
        match.name,
        match.subtitle,
        match.center,
        match.bbox,
        match.kind === "district"
          ? "district"
          : match.kind === "ward"
            ? "ward"
            : match.kind === "hotspot"
              ? "hotspot"
              : "landmark",
      );
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ready, archiveReady, timeline, localities, selectedCityId]);

  const parsedCoordinate = useMemo(() => {
    const m =
      /^\s*([+-]?\d+(?:\.\d+)?)\s*[,\s]\s*([+-]?\d+(?:\.\d+)?)\s*$/.exec(
        searchQuery,
      );
    if (!m) return null;
    const lat = Number(m[1]);
    const lon = Number(m[2]);
    if (
      !Number.isFinite(lat) ||
      !Number.isFinite(lon) ||
      Math.abs(lat) > 85 ||
      Math.abs(lon) > 180
    ) {
      return null;
    }
    return { lat, lon };
  }, [searchQuery]);

  const filteredLocalities = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return localities.slice(0, 8);
    return localities
      .filter(
        (l) =>
          l.name.toLowerCase().includes(q) ||
          l.subtitle.toLowerCase().includes(q) ||
          l.id.toLowerCase().includes(q),
      )
      .slice(0, 10);
  }, [localities, searchQuery]);

  function handleResetView() {
    setSearchQuery("");
    setSearchOpen(false);
    mapRef.current?.flyTo({
      center: [activeCity.centerLatLon[1], activeCity.centerLatLon[0]],
      zoom: activeCity.zoom,
      bearing: 0,
      pitch: 0,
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
        "relative flex h-full w-full flex-col bg-canvas",
        fullscreen && "map-expanded",
      )}
    >
      {!release && (
        <div className="city-note flex items-center gap-2 border-b border-ink/[0.08] bg-panel px-5 py-2 text-xs text-soft">
          <Info className="h-3.5 w-3.5 shrink-0 text-accent" />
          <span>
            <strong>{activeCity.name}:</strong> Processed velocity GeoTIFFs are
            not available in a verified B0 release. Showing the study extent and
            published context only.
          </span>
        </div>
      )}

      {ready && (
        <MapLab
          restoreArea={setRestoreArea}
          map={ready}
          setGraphite={setGraphite}
          cities={cities}
          layers={layers}
          setLayers={setLayers}
          grid={timeline}
          area={selectedArea}
          historyOn={historyOn}
          setHistory={setHistory}
        />
      )}
      {/* Full-Viewport Map Canvas (explicit mobile height + absolute fill ensures WebGL canvas never collapses) */}
      <div className="map-field relative min-h-0 w-full flex-1">
        <div ref={mapContainerRef} className="absolute inset-0 h-full w-full" />

        {layerError && (
          <p
            role="alert"
            className="absolute left-3 bottom-40 z-10 rounded-md p-2 bg-panel text-xs"
          >
            A layer could not load.{" "}
            <button
              className="text-accent"
              onClick={() => window.location.reload()}
            >
              Reload map
            </button>
          </p>
        )}
        {mapFailed && (
          <div
            role="alert"
            className="absolute inset-0 z-20 bg-panel flex flex-col items-center justify-center gap-4 p-4"
          >
            <p>
              WebGL map unavailable. Enable hardware acceleration or use the
              catalogue.
            </p>
            <a className="control" href="/data">
              Data catalogue
            </a>
          </div>
        )}
        {lookupFailed && release && (
          <div
            role="alert"
            className="absolute left-3 top-28 bg-panel z-10 p-2 text-xs rounded-md"
          >
            Area data incomplete.{" "}
            <button
              className="text-accent"
              onClick={() => setRetry((v) => v + 1)}
            >
              Retry
            </button>
          </div>
        )}
        {basemapFallback && graphite && (
          <p className="absolute bottom-36 left-3 bg-panel px-2 rounded text-xs">
            Basemap unavailable · Coordinate grid
          </p>
        )}
        {/* Top-left Study Region Pill Dock + Locality Search */}
        <div className="absolute left-4 top-4 z-30 flex flex-wrap items-start gap-2.5 pr-16">
          {selectedCityId === "delhi_ncr" && (
            <div
              className="relative w-[min(290px,calc(100vw-120px))] z-20"
              onBlur={(e) => {
                if (!e.currentTarget.contains(e.relatedTarget))
                  setSearchOpen(false);
              }}
            >
              <div className="flex items-center rounded-lg border border-ink/[0.14] bg-panel/95 px-3 py-1.5 backdrop-blur-md transition-colors focus-within:border-accent">
                <Search className="mr-2 h-3.5 w-3.5 shrink-0 text-muted" />
                <input
                  type="text"
                  aria-label="Search Delhi NCR locality, ward, or district"
                  value={searchQuery}
                  onFocus={() => setSearchOpen(true)}
                  onKeyDown={(e) => {
                    if (e.key === "Escape") setSearchOpen(false);
                  }}
                  onChange={(e) => {
                    setSearchQuery(e.target.value);
                    setSearchOpen(true);
                  }}
                  placeholder="Locality, ward, landmark, or lat, lon"
                  className="w-full bg-transparent text-xs text-ink placeholder:text-muted focus:outline-none"
                />
                {searchQuery && (
                  <button
                    type="button"
                    aria-label="Clear locality search"
                    onClick={() => {
                      setSearchQuery("");
                      setSearchOpen(false);
                    }}
                    className="ml-1 text-muted hover:text-ink"
                  >
                    <X className="h-3 w-3" />
                  </button>
                )}
              </div>

              {searchOpen &&
                searchQuery.trim() &&
                !parsedCoordinate &&
                filteredLocalities.length === 0 && (
                  <div
                    role="status"
                    className="bg-panel rounded-lg p-3 text-xs mt-2"
                  >
                    No matching locality.
                  </div>
                )}
              {searchOpen &&
                (parsedCoordinate !== null ||
                  filteredLocalities.length > 0) && (
                  <div className="mt-1.5 max-h-64 overflow-y-auto rounded-xl border border-ink/[0.16] bg-canvas p-1.5 shadow-2xl">
                    {parsedCoordinate && (
                      <button
                        type="button"
                        onClick={() => {
                          const { lat, lon } = parsedCoordinate;
                          setSearchOpen(false);
                          mapRef.current?.flyTo({
                            center: [lon, lat],
                            zoom: 13.2,
                            duration: 700,
                          });
                          selectBlock(lon, lat);
                        }}
                        className="flex w-full items-start justify-between gap-2 rounded-lg px-2.5 py-2 text-left text-xs transition-colors hover:bg-panel border-b border-ink/[0.08] mb-1"
                      >
                        <div className="min-w-0">
                          <div className="truncate font-semibold text-accent">
                            Jump to coordinate {parsedCoordinate.lat.toFixed(4)}
                            °N, {parsedCoordinate.lon.toFixed(4)}°E
                          </div>
                          <div className="truncate text-[11px] text-muted">
                            Inspect nearest verified grid summary (WGS84)
                          </div>
                        </div>
                        <span className="shrink-0 font-mono text-[11px] text-soft">
                          Coord
                        </span>
                      </button>
                    )}
                    {filteredLocalities.map((loc) => (
                      <button
                        key={loc.id}
                        type="button"
                        onClick={() => {
                          setSearchQuery(loc.name);
                          setSearchOpen(false);
                          if (loc.timeseries_key) {
                            selectTimeseriesKey(
                              loc.timeseries_key,
                              loc.name,
                              loc.subtitle,
                              loc.center,
                              loc.bbox,
                              loc.kind,
                            );
                          } else {
                            mapRef.current?.fitBounds(
                              [
                                [loc.bbox[0], loc.bbox[1]],
                                [loc.bbox[2], loc.bbox[3]],
                              ],
                              { padding: 60, maxZoom: 12.8, duration: 700 },
                            );
                            onSelectAreaRef.current?.({
                              id: loc.id,
                              title: loc.name,
                              subtitle: loc.subtitle,
                              kind: "empty_nodata",
                              lon: loc.center[0],
                              lat: loc.center[1],
                              validPx: loc.valid_px,
                              medianVelMmyr: loc.median_vel_mmyr,
                              meanVelMmyr: loc.median_vel_mmyr,
                              medianStdMmyr: loc.median_std_mmyr,
                              coverageNote:
                                "District lies mostly outside the masked urban SAR swath; fewer than 50 reliable B0 pixels intersect it.",
                            });
                          }
                        }}
                        className="flex w-full items-center justify-between rounded-xl px-2.5 py-2 text-left text-xs hover:bg-ink/[0.06]"
                      >
                        <div className="min-w-0 pr-2">
                          <div className="truncate font-medium text-ink">
                            {loc.name}
                          </div>
                          <div className="truncate text-[11px] text-muted">
                            {loc.subtitle}
                          </div>
                        </div>
                        <span className="shrink-0 font-mono text-[11px] text-accent">
                          {loc.median_vel_mmyr !== null
                            ? `${loc.median_vel_mmyr > 0 ? "+" : ""}${loc.median_vel_mmyr}`
                            : "—"}
                        </span>
                      </button>
                    ))}
                  </div>
                )}
            </div>
          )}
        </div>

        {/* Top-right Circular Workstation Controls */}
        <div className="absolute right-4 top-4 z-10 flex flex-col gap-2">
          <button
            type="button"
            title="Zoom in"
            onClick={() => mapRef.current?.zoomIn()}
            aria-label="Zoom in map"
            className="flex h-10 w-10 items-center justify-center rounded-lg border border-ink/[0.12] bg-panel/95 text-ink backdrop-blur-md transition-colors hover:border-accent hover:text-accent"
          >
            <ZoomIn className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            title="Zoom out"
            onClick={() => mapRef.current?.zoomOut()}
            aria-label="Zoom out map"
            className="flex h-10 w-10 items-center justify-center rounded-lg border border-ink/[0.12] bg-panel/95 text-ink backdrop-blur-md transition-colors hover:border-accent hover:text-accent"
          >
            <ZoomOut className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleResetView}
            title="Reset view"
            aria-label="Reset map center"
            className="flex h-10 w-10 items-center justify-center rounded-lg border border-ink/[0.12] bg-panel/95 text-ink backdrop-blur-md transition-colors hover:border-accent hover:text-accent"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={handleToggleFullscreen}
            title={fullscreen ? "Exit fullscreen" : "Fullscreen"}
            aria-label={
              fullscreen ? "Exit map fullscreen" : "Enter map fullscreen"
            }
            className="flex h-10 w-10 items-center justify-center rounded-lg border border-ink/[0.12] bg-panel/95 text-ink backdrop-blur-md transition-colors hover:border-accent hover:text-accent"
          >
            {fullscreen ? (
              <Minimize2 className="h-3.5 w-3.5" />
            ) : (
              <Maximize2 className="h-3.5 w-3.5" />
            )}
          </button>
        </div>

        {release &&
          !(historyOn && timeline) &&
          (layers.velocity ||
            layers.uncertainty ||
            layers.mask ||
            layers.temporalCoherence) && (
            <div className="map-key">
              <small
                className="block text-muted"
                title="Overview colours show subpixel coverage. Queries use native measurements."
              >
                {overview ? "Overview blend" : "Native cells"} ·{" "}
                {delhiB0Raster.posting_m.toFixed(1)} m
              </small>
              <b>
                {layers.mask
                  ? "Quality mask"
                  : layers.temporalCoherence
                    ? "Temporal coherence"
                    : layers.uncertainty
                      ? "Uncertainty · mm/yr"
                      : "LOS velocity · mm/yr"}
              </b>
              {layers.mask || layers.temporalCoherence ? (
                <>
                  <div className={layers.mask ? "mask-key" : "tc-key"} />
                  <span>
                    {layers.mask ? "Green · valid" : "≤ 0.70 to 1.00"}
                  </span>
                </>
              ) : (
                <>
                  <div>
                    {(layers.uncertainty
                      ? delhiB0Raster.uncertainty_bins
                      : delhiB0Raster.velocity_bins
                    ).map((bin) => (
                      <button
                        aria-label={bin.label}
                        onClick={() =>
                          setLegend(legend === bin.label ? "" : bin.label)
                        }
                        key={bin.id}
                        title={bin.label}
                        style={{ backgroundColor: bin.hex }}
                      />
                    ))}
                  </div>
                  <span>
                    {legend || (layers.uncertainty ? "Lower" : "Away")}
                    <small>{legend || layers.uncertainty ? "" : "0"}</small>
                    {legend ? "" : layers.uncertainty ? "Higher" : "Toward"}
                  </span>
                </>
              )}
            </div>
          )}
        {/* Bottom-left Action Trigger for Area & 61-Epoch Time Series */}
        {!searchOpen && selectedCityId === "delhi_ncr" && selectedArea && (
          <a
            href="#area-inspector"
            onClick={() => setFullscreen(false)}
            className="area-link inline-flex items-center gap-2 absolute z-10 rounded-lg border border-ink/[0.12] bg-panel/95 px-3.5 py-1.5 text-[11px] text-ink backdrop-blur-md transition-colors hover:border-accent hover:text-ink"
          >
            <span className="h-1.5 w-1.5 rounded-lg bg-accent" />
            <span className="max-w-[230px] truncate font-medium">
              {selectedArea.title}
            </span>
            {selectedArea.medianVelMmyr !== null && (
              <span className="font-mono text-accent">
                {selectedArea.medianVelMmyr > 0 ? "+" : ""}
                {selectedArea.medianVelMmyr.toFixed(1)} mm/yr
              </span>
            )}
            <span className="text-muted">· Inspect ↓</span>
          </a>
        )}

        {/* Bottom-right Coordinate & Projection Telemetry */}
        <div className="pointer-events-none absolute bottom-5 right-2 z-10 flex items-center gap-2 rounded-lg border border-ink/[0.1] bg-panel/95 px-2.5 py-1 sm:px-3.5 sm:py-1.5 font-mono text-[11px] sm:text-[11px] text-ink backdrop-blur-md">
          <Compass className="h-3 w-3 sm:h-3.5 sm:w-3.5 text-accent" />
          <span
            ref={coordsRef}
            aria-label="Map coordinates"
            className="tabular-nums"
          >
            {`${activeCity.centerLatLon[0].toFixed(4)}°N, ${activeCity.centerLatLon[1].toFixed(4)}°E`}
          </span>
          <span className="hidden xl:inline text-muted">·</span>
          <span className="hidden xl:inline text-muted">WGS84</span>
        </div>
      </div>
    </div>
  );
}
