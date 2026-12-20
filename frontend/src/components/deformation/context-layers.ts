import type {
  Map as MapView,
  LayerSpecification,
  SourceSpecification,
  GeoJSONSource,
} from "maplibre-gl";
import type { Feature, FeatureCollection } from "geojson";
import type { Release } from "@/lib/data/releases";
import { rect, type XY } from "./spatial";

export const bases = [
  "Graphite",
  "Street",
  "Satellite",
  "Terrain",
  "Grid",
] as const;
export type Base = (typeof bases)[number];
export const options = {
  roads: "Roads",
  rail: "Railways",
  building: "Buildings · z14+",
  water: "Water",
  wells: "CGWB wells",
  extent: "Raster extent",
};
export type Overlay = keyof typeof options;
export const usesOSM = (base: Base, flags: Overlay[]) =>
  base === "Street" || flags.some((f) => !["wells", "extent"].includes(f));
export function geo(map: MapView, name: string, features: Feature[]) {
  const data: FeatureCollection = { type: "FeatureCollection", features };
  const src = map.getSource<GeoJSONSource>(name);
  if (src) src.setData(data);
  else
    map.addSource(name, { type: "geojson", data, tolerance: 0, maxzoom: 22 });
}
export function context(
  map: MapView,
  base: Base,
  flags: Overlay[],
  release: Release | undefined,
) {
  function source(id: string, data: SourceSpecification) {
    if (!map.getSource(id)) map.addSource(id, data);
  }
  function show(id: string, on: boolean) {
    if (map.getLayer(id))
      map.setLayoutProperty(id, "visibility", on ? "visible" : "none");
  }
  function layer(on: boolean, l: LayerSpecification, before?: string) {
    if (on && !map.getLayer(l.id)) map.addLayer(l, before);
    show(l.id, on);
  }
  for (const id of ["dark-basemap", "dark-labels"])
    show(id, base === "Graphite");
  const under = "graticule-lines";
  const sat = base === "Satellite",
    terrain = base === "Terrain",
    street = base === "Street";
  if (sat)
    source("context-s2", {
      type: "raster",
      tiles: [
        "https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg",
      ],
      tileSize: 256,
      maxzoom: 14,
    });
  layer(sat, { id: "s2", source: "context-s2", type: "raster" }, under);
  if (terrain)
    source("context-dem", {
      type: "raster-dem",
      encoding: "terrarium",
      tiles: [
        "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png",
      ],
      maxzoom: 15,
      tileSize: 256,
    });
  layer(
    terrain,
    {
      id: "terrain",
      source: "context-dem",
      type: "hillshade",
      paint: {
        "hillshade-exaggeration": 0.8,
        "hillshade-highlight-color": "#cfdfbf",
        "hillshade-shadow-color": "#061220",
      },
    },
    under,
  );
  if (usesOSM(base, flags))
    source("context-osm", {
      type: "vector",
      url: "https://tiles.openfreemap.org/planet",
    });
  const osm = { source: "context-osm" };
  layer(
    street,
    {
      id: "street-land",
      type: "background",
      paint: { "background-color": "#273447" },
    },
    under,
  );
  layer(
    street,
    {
      ...osm,
      id: "street-water",
      "source-layer": "water",
      type: "fill",
      paint: { "fill-color": "#123459" },
    },
    under,
  );
  layer(
    street,
    {
      ...osm,
      id: "street-lines",
      "source-layer": "transportation",
      type: "line",
      paint: {
        "line-color": "#bccadb",
        "line-opacity": 0.63,
        "line-width": ["interpolate", ["linear"], ["zoom"], 7, 0.6, 16, 2.5],
      },
    },
    "dark-labels",
  );
  layer(street, {
    ...osm,
    id: "place",
    "source-layer": "place",
    type: "symbol",
    layout: {
      "text-field": ["coalesce", ["get", "name:en"], ["get", "name"]],
      "text-font": ["Noto Sans Regular"],
      "text-size": 12,
    },
    paint: {
      "text-color": "#fff",
      "text-halo-color": "#101727",
      "text-halo-width": 1.5,
    },
  });
  for (const id of ["roads", "rail"] as const) {
    layer(flags.includes(id), {
      ...osm,
      id,
      "source-layer": "transportation",
      type: "line",
      filter:
        id === "rail"
          ? ["==", "class", "rail"]
          : ["!in", "class", "rail", "transit", "ferry", "aerialway", "path"],
      paint: {
        "line-color": id === "roads" ? "#f4b860" : "#f4e6ff",
        "line-width": id === "roads" ? 1.5 : 2.5,
        "line-dasharray": id === "rail" ? [3, 1] : [1, 0],
      },
    });
  }
  for (const id of ["water", "building"] as const)
    layer(flags.includes(id), {
      ...osm,
      id,
      "source-layer": id,
      type: "fill",
      paint: {
        "fill-color": id === "water" ? "#279bff" : "#f6d1a0",
        "fill-opacity": 0.75,
      },
    });
  layer(flags.includes("water"), {
    ...osm,
    id: "waterway",
    "source-layer": "waterway",
    type: "line",
    paint: { "line-color": "#279bff", "line-width": 2 },
  });
  if (flags.includes("wells"))
    source("context-wells", { type: "geojson", data: "/data/cgwb.geojson" });
  layer(flags.includes("wells"), {
    id: "wells",
    source: "context-wells",
    type: "circle",
    paint: {
      "circle-color": "#43d6ff",
      "circle-radius": 6,
      "circle-stroke-color": "#071625",
      "circle-stroke-width": 2,
    },
  });
  if (!release) return;
  const [w, s, e, n] = release.meta.wgs84_bounds;
  source("context-extent", { type: "geojson", data: rect([w, s], [e, n]) });
  layer(flags.includes("extent"), {
    id: "extent",
    source: "context-extent",
    type: "line",
    paint: {
      "line-color": "#eff6ff",
      "line-width": 1.5,
      "line-dasharray": [4, 3],
    },
  });
  for (const name of ["districts", "wards"]) {
    const id = name + "-hit";
    layer(
      map.getLayoutProperty(name + "-outline", "visibility") !== "none" &&
        release.meta.city_id === "delhi_ncr",
      { id, source: name + "-src", type: "fill", paint: { "fill-opacity": 0 } },
      "hotspots-fill",
    );
  }
}

export function initDrawing(map: MapView) {
  geo(map, "draw", []);
  geo(map, "clusters", []);
  map.addLayer({
    id: "cluster-lines",
    type: "line",
    source: "clusters",
    paint: {
      "line-width": ["case", ["==", ["get", "selected"], true], 5, 2],
      "line-color": ["case", ["<", ["get", "sign"], 0], "#ff9864", "#4bd5ff"],
    },
  });
  map.addLayer({
    id: "draw-fill",
    type: "fill",
    source: "draw",
    filter: ["==", "$type", "Polygon"],
    paint: { "fill-opacity": 0.14, "fill-color": "#50c9a7" },
  });
  map.addLayer({
    id: "draw-path",
    type: "line",
    source: "draw",
    paint: {
      "line-color": ["case", ["has", "pin"], "#f4b860", "#50ffe0"],
      "line-width": 3,
    },
  });
  map.addLayer({
    id: "draw-dot",
    type: "circle",
    source: "draw",
    filter: ["==", "$type", "Point"],
    paint: {
      "circle-color": ["case", ["has", "pin"], "#f4b860", "#50ffe0"],
      "circle-radius": 6,
      "circle-stroke-color": "#0b1017",
      "circle-stroke-width": 2,
    },
  });
}
export function mapPadding(map: MapView) {
  const { clientWidth: w, clientHeight: h } = map.getCanvas();
  return w > 690
    ? { left: 360, right: 72, top: 32, bottom: 42 }
    : { left: 24, right: 32, top: Math.floor(h * 0.57), bottom: 42 };
}
export function fit(map: MapView, coords: XY[]) {
  const x = coords.map((c) => c[0]),
    y = coords.map((c) => c[1]);
  map.fitBounds(
    [
      [Math.min(...x), Math.min(...y)],
      [Math.max(...x), Math.max(...y)],
    ],
    { maxZoom: 14, padding: mapPadding(map), duration: 0 },
  );
}
