"use client";
import {
  useEffect,
  useRef,
  useState,
  type Dispatch,
  type SetStateAction,
} from "react";
import {
  MapPinned,
  Scan,
  History as Clock,
  Flame,
  Share2,
  X,
} from "lucide-react";
import type { Map as MapView, MapMouseEvent } from "maplibre-gl";
import type { Feature } from "geojson";
import { useWorkspace } from "@/components/layout/app-shell";
import { useReadingMode } from "@/lib/mode-context";
import type { CityProfile } from "@/lib/data/types";
import { releaseFor } from "@/lib/data/releases";
import type {
  DeformationLayerState,
  GridStatsDataset,
} from "./deformation-map";
import type { SelectedAreaData } from "./area-inspector-panel";
import {
  bases,
  options,
  usesOSM,
  context,
  geo,
  initDrawing,
  fit,
  mapPadding,
  type Base,
  type Overlay,
} from "./context-layers";
import {
  readCoordinates,
  readGeometry,
  rect,
  polygon,
  point,
  validCoords,
  lengthKm,
  type XY,
  type Shape,
  type Cluster,
  type Measurement,
} from "./spatial";
import { useDates, History, firstFrame, type Frame } from "./history";
import { useChatContext } from "@/lib/chat/chat-context";
import { Report, exportMap, fmt, save, provenanceFor } from "./analysis-report";
import { dharaClient } from "@/lib/data/client";

const panels = {
  Map: MapPinned,
  Measure: Scan,
  History: Clock,
  Clusters: Flame,
  Share: Share2,
};
type Panel = keyof typeof panels;
type Tool = "Point" | "Rectangle" | "Polygon" | "Distance";
const tools: Tool[] = ["Point", "Rectangle", "Polygon", "Distance"];
const storage = "dhara-view-1";
const guidance =
  "Select a point or draw a region. Coordinates use latitude, longitude.";
function coordinates(s: Shape) {
  return (
    s.type === "Point" ? [s.coordinates] : s.coordinates[0].slice(0, -1)
  ) as XY[];
}

const overlays = Object.keys(options) as Overlay[];
type Props = {
  map: MapView;
  cities: CityProfile[];
  grid: GridStatsDataset | null;
  area?: SelectedAreaData | null;
  layers: DeformationLayerState;
  setLayers: Dispatch<SetStateAction<DeformationLayerState>>;
  historyOn: boolean;
  restoreArea: (id: string) => void;
  setGraphite: (on: boolean) => void;
  setHistory: (on: boolean) => void;
};
export function MapLab({
  map,
  cities,
  grid,
  area,
  layers,
  setLayers,
  historyOn,
  restoreArea,
  setGraphite,
  setHistory,
}: Props) {
  const { city, setCity } = useWorkspace(),
    { mode } = useReadingMode();
  const release = releaseFor(city);
  const available = !!release;
  const meta = release?.meta;
  const study = meta?.wgs84_bounds;
  const provenance = release && provenanceFor(release);
  const [panel, open] = useState<Panel | null>(null);
  const [base, change] = useState<Base>("Graphite");
  const [flags, toggle] = useState<Overlay[]>(["extent"]);
  const [entry, input] = useState("");
  const [tool, pick] = useState<Tool | null>(null);
  const [nodes, edit] = useState<XY[]>([]);
  const [shape, select] = useState<Shape | null>(null);
  const [result, report] = useState<Measurement | null>(null);
  const [pin, setPin] = useState<Measurement | null>(null);
  const { setMeasurements } = useChatContext();
  useEffect(() => {
    setMeasurements(
      available && result ? (pin ? [pin, result] : [result]) : [],
    );
    return () => setMeasurements([]);
  }, [available, result, pin, setMeasurements]);
  const [message, say] = useState("");
  const [problem, warn] = useState("");
  const [frame, setFrame] = useState<Frame>({
    ...firstFrame,
    index: (meta?.epoch_count ?? 1) - 1,
  });
  const [feature, inspect] = useState<Feature | null>(null);
  const [threshold, limit] = useState(
    String(meta?.hotspot_rule.threshold_mmyr ?? ""),
  );
  const [minimum, count] = useState(
    String(meta?.hotspot_rule.min_cluster_pixels ?? ""),
  );
  const [groups, list] = useState<Cluster[]>([]);
  const [group, focus] = useState<Cluster | null>(null);
  const [busy, wait] = useState(false);
  const [link, showLink] = useState("");
  const [saved, bookmark] = useState("");
  const worker = useRef<Worker | null>(null),
    seq = useRef(0);
  const [vertex, setVertex] = useState<number | null>(null);
  const [place, search] = useState("");
  const noTiles = base === "Grid" && !usesOSM(base, flags);
  const frameOn = available && historyOn && !!grid;
  useDates(map, grid, frameOn ? frame : null, layers.opacity);
  function clear() {
    seq.current++;
    wait(false);
    pick(null);
    select(null);
    edit([]);
    report(null);
    say("");
    inspect(null);
    setVertex(null);
  }
  function submit(
    request: { geometry: Shape } | { threshold: number; minimum: number },
  ) {
    if (!release || !meta) return;
    const id = ++seq.current;
    if ("geometry" in request) report(null);
    if ("geometry" in request && dharaClient.hasLiveApi()) {
      say("");
      wait(true);
      void dharaClient
        .analyzeAreaRemote(city, request.geometry)
        .then((remote) => {
          if (id !== seq.current) return;
          if (!remote || typeof remote !== "object")
            throw Error("Empty response");
          const res = remote as Measurement & {
            area_m2: number;
            perimeter_km: number;
            city_id: string;
            dataset: string;
            run_id: string;
            spatial_support: string;
          };
          const v = res.velocity;
          const { valid, inside, total, coverage } = res;
          if (
            res.run_id !== meta.run_id ||
            res.dataset !== release.dataset ||
            res.city_id !== city ||
            res.geometry?.type !== request.geometry.type ||
            JSON.stringify(res.geometry.coordinates) !==
              JSON.stringify(request.geometry.coordinates) ||
            ![res.area_m2, res.perimeter_km].every(
              (n) => Number.isFinite(n) && n >= 0,
            ) ||
            ![res.uncertainty, res.coherence].every(
              (n) => n === null || Number.isFinite(n),
            ) ||
            total === null ||
            ![valid, inside, total].every(Number.isSafeInteger) ||
            valid < 0 ||
            valid > inside ||
            inside > total ||
            (total === 0
              ? coverage !== null
              : coverage === null ||
                !Number.isFinite(coverage) ||
                Math.abs(coverage - (100 * valid) / total) > 1e-6) ||
            (valid === 0
              ? v !== null ||
                !["outside_coverage", "masked_out"].includes(res.status)
              : !["measured", "partial_coverage"].includes(res.status) ||
                !v ||
                ![
                  v.min,
                  v.max,
                  v.median,
                  v.mean,
                  v.sd,
                  v.p05,
                  v.p10,
                  v.p90,
                  v.p95,
                ].every(Number.isFinite) ||
                !Array.isArray(v.histogram) ||
                !v.histogram.every((n) => Number.isSafeInteger(n) && n >= 0) ||
                v.histogram.reduce((a, b) => a + b, 0) !== valid) ||
            res.spatial_support !==
              (city === "delhi_ncr" ? "native_38_7m_pixels" : "native_pixels")
          ) {
            throw new Error("Native coverage unavailable");
          }
          report({
            geometry: res.geometry,
            areaM2: res.area_m2,
            perimeterKm: res.perimeter_km,
            valid,
            inside,
            total,
            coverage,
            status: res.status,
            velocity: v,
            uncertainty: res.uncertainty,
            coherence: res.coherence,
          });
          say("Computed via live FastAPI spatial index");
          wait(false);
        })
        .catch(() => {
          if (id !== seq.current) return;
          wait(false);
          say("Native API measurement unavailable. Retry the selection.");
        });
      return;
    }
    dispatchWorker(id, request);
  }
  function dispatchWorker(
    id: number,
    request: { geometry: Shape } | { threshold: number; minimum: number },
  ) {
    if (!worker.current) {
      const w = new Worker(new URL("./native.worker.ts", import.meta.url));
      worker.current = w;
      w.onmessage = ({ data }) => {
        if (data.id !== seq.current) return;
        wait(false);
        if (data.error) {
          say(data.error);
          return;
        }
        if (Array.isArray(data.result)) {
          list(data.result);
          focus(data.result[0] ?? null);
          say(data.result.length + " clusters found");
        } else report(data.result);
      };
      w.onerror = () => {
        w.terminate();
        worker.current = null;
        wait(false);
        say("Analysis worker unavailable. Retry the selection.");
      };
    }
    say("");
    wait(true);
    worker.current.postMessage({ city, id, ...request });
  }
  function measure(raw: unknown, zoom = false) {
    try {
      const s = readGeometry(raw);
      clear();
      select(s);
      submit({ geometry: s });
      if (zoom) fit(map, coordinates(s));
    } catch (e) {
      say(e instanceof Error ? e.message : "Invalid geometry");
    }
  }
  function chooseGroup(c: Cluster, zoom = true) {
    focus(c);
    open("Clusters");
    if (zoom) fit(map, [c.center]);
  }
  function tab(next: Panel | null) {
    say("");
    open(next);
    if (next !== "Measure") {
      pick(null);
      edit([]);
      setVertex(null);
    }
    if (next === "History") setHistory(true);
    if (next === "Measure" || next === "Clusters") setHistory(false);
  }
  function begin(t: Tool) {
    clear();
    pick(t);
  }
  function add(c: XY) {
    if (vertex !== null && shape) {
      const geometry = structuredClone(shape);
      if (geometry.type === "Point") geometry.coordinates = c;
      else {
        geometry.coordinates[0][vertex] = c;
        if (!vertex)
          geometry.coordinates[0][geometry.coordinates[0].length - 1] = c;
      }
      measure(geometry);
      return;
    }
    if (tool === "Point") measure(point(c));
    else if (tool === "Rectangle" && nodes.length) measure(rect(nodes[0], c));
    else if (tool) edit([...nodes, c]);
  }
  useEffect(() => {
    initDrawing(map);
    const onError = (e: { sourceId?: string }) => {
      if (e.sourceId?.startsWith("context-"))
        warn(
          e.sourceId.slice(8) + " source unavailable. Retry or choose Grid.",
        );
    };
    map.on("error", onError);
    return () => {
      map.off("error", onError);
      worker.current?.terminate();
      worker.current = null;
    };
  }, [map]);
  useEffect(() => {
    context(map, base, flags, release);
    setGraphite(base === "Graphite");
  }, [map, base, flags, release, layers.wards, layers.districts, setGraphite]);
  useEffect(() => {
    const shapes: Feature[] = [];
    if (available) {
      if (pin)
        shapes.push({
          type: "Feature",
          geometry: pin.geometry,
          properties: { pin: true },
        });
      if (shape)
        shapes.push({ type: "Feature", geometry: shape, properties: {} });
      if (nodes.length > 1)
        shapes.push({
          type: "Feature",
          geometry: { type: "LineString", coordinates: nodes },
          properties: {},
        });
      for (const c of nodes)
        shapes.push({ type: "Feature", geometry: point(c), properties: {} });
    }
    geo(map, "draw", shapes);
  }, [map, available, pin, shape, nodes]);
  useEffect(() => {
    geo(
      map,
      "clusters",
      available && !frameOn
        ? groups.map((c) => ({
            type: "Feature",
            geometry: c.geometry,
            properties: {
              id: c.id,
              sign: c.sign,
              selected: group?.id === c.id,
            },
          }))
        : [],
    );
  }, [map, available, groups, group, frameOn]);
  useEffect(() => {
    if (!available) {
      clear();
      list([]);
      focus(null);
      setPin(null);
      setHistory(false);
      open(null);
    }
  }, [available, setHistory]);
  const click = useRef<(e: MapMouseEvent) => void>(() => {});
  click.current = (e) => {
    const coords = e.lngLat.wrap().toArray() as XY;
    if (tool || vertex !== null) {
      add(coords);
      return;
    }
    const hits = map.queryRenderedFeatures(e.point, {
      layers: [
        "cluster-lines",
        "wells",
        "building",
        "water",
        "waterway",
        "rail",
        "roads",
        "place",
        "wards-hit",
        "districts-hit",
        "street-lines",
        "street-water",
        "reference-point-layer",
        "literature-layer",
        "hotspots-fill",
      ].filter((id) => map.getLayer(id)),
    });
    const hot = hits.find((f) => f.layer.id === "cluster-lines");
    const candidate = groups.find((c) => c.id === hot?.properties.id);
    if (candidate && panel !== "Measure" && !frameOn) {
      chooseGroup(candidate, false);
      return;
    }
    if (frameOn) return;
    const hit = hits[0];
    if (
      available &&
      (panel === "Measure" ||
        !hits.some((f) =>
          [
            "hotspots-fill",
            "reference-point-layer",
            "literature-layer",
          ].includes(f.layer.id),
        ))
    ) {
      open("Measure");
      measure(point(coords));
    }
    if (hit) {
      const source = hit.layer.id;
      inspect({
        type: "Feature",
        geometry:
          source === "wells"
            ? point([hit.properties.longitude, hit.properties.latitude])
            : hit.geometry,
        properties: {
          ...hit.properties,
          layer: source,
          scope:
            source === "wells" ? "Archived well" : "Rendered tile fragment",
          attribution:
            source === "wells"
              ? "CGWB / NWIC NWDP"
              : source.endsWith("-hit")
                ? hit.properties.license
                : source.startsWith("hotspots") || source.endsWith("-layer")
                  ? meta?.run_id
                  : "OpenFreeMap / OpenMapTiles / © OpenStreetMap contributors ODbL",
        },
      });
      if (!available) open("Map");
    } else inspect(null);
  };
  useEffect(() => {
    const handler = (e: MapMouseEvent) => click.current(e);
    map.on("click", handler);
    return () => {
      map.off("click", handler);
    };
  }, [map]);
  const drawing = !!tool || vertex !== null || panel === "Measure";
  useEffect(() => {
    map.getCanvas().dataset.tool = drawing ? "active" : "";
    map.getCanvas().style.cursor = drawing ? "crosshair" : "";
  }, [map, drawing]);
  function share() {
    const url = new URL("/deformation", location.origin);
    url.searchParams.set("mode", mode);
    url.searchParams.set(
      "view",
      JSON.stringify({
        city,
        dataset: release?.dataset,
        center: map.getCenter().wrap().toArray(),
        zoom: map.getZoom(),
        bearing: map.getBearing(),
        pitch: map.getPitch(),
        base,
        flags,
        layers,
        shape,
        areaId: available ? area?.id : undefined,
        frame: frameOn ? frame : null,
      }),
    );
    if (url.href.length > 7900) {
      say("Selection exceeds share URL length. Export GeoJSON instead.");
      return "";
    }
    return url.href;
  }
  useEffect(() => {
    try {
      bookmark(localStorage.getItem(storage) ?? "");
    } catch {}
    const raw = new URLSearchParams(location.search).get("view");
    if (!raw) return;
    try {
      if (raw.length > 7900) throw Error();
      const v = JSON.parse(raw),
        f = v.frame;
      const target = releaseFor(v.city);
      const valid = cities.find((c) => c.cityId === v.city);
      if (
        !valid ||
        (v.dataset && target?.dataset !== v.dataset) ||
        !validCoords(v.center) ||
        ![v.zoom, v.bearing, v.pitch, v.layers.opacity].every(
          Number.isFinite,
        ) ||
        v.zoom < 0 ||
        v.zoom > 22 ||
        v.pitch < 0 ||
        v.pitch > 60 ||
        v.layers.opacity < 0 ||
        v.layers.opacity > 1 ||
        !bases.includes(v.base) ||
        !Array.isArray(v.flags) ||
        !v.flags.every((k: Overlay) => overlays.includes(k))
      )
        throw Error();
      const settings = { ...layers };
      for (const k of Object.keys(
        settings,
      ) as (keyof DeformationLayerState)[]) {
        if (k === "opacity") settings.opacity = v.layers.opacity;
        else if (typeof v.layers[k] === "boolean") settings[k] = v.layers[k];
        else if (k === "transitCorridors" && v.layers[k] === undefined)
          settings[k] = false;
        else throw Error();
      }
      if (
        [
          settings.mask,
          settings.uncertainty,
          settings.temporalCoherence,
          settings.velocity,
        ].filter(Boolean).length > 1
      )
        throw Error();
      if (
        f &&
        (![f.index, f.compare, f.split].every(Number.isInteger) ||
          f.index < 0 ||
          f.index >= (target?.meta.epoch_count ?? 0) ||
          f.compare < -1 ||
          f.compare >= (target?.meta.epoch_count ?? 0) ||
          f.split < 1 ||
          f.split > 99)
      )
        throw Error();
      const geometry = v.shape ? readGeometry(v.shape) : null;
      if (valid.cityId !== city) {
        setCity(valid.cityId);
        return;
      }
      const cleanUrl = new URL(location.href);
      cleanUrl.searchParams.delete("view");
      window.history.replaceState(window.history.state, "", cleanUrl);
      setLayers(settings);
      change(v.base);
      toggle(
        v.flags.filter((id: Overlay) => id !== "wells" || city === "delhi_ncr"),
      );
      if (target) {
        if (typeof v.areaId === "string") restoreArea(v.areaId);
        if (geometry) {
          measure(geometry);
          open("Measure");
        }
        if (f) {
          setFrame(f);
          setHistory(true);
          open("History");
        }
      }
      const id = requestAnimationFrame(() => {
        if (f && target) setHistory(true);
        map.stop();
        map.jumpTo({
          center: v.center,
          zoom: v.zoom,
          bearing: v.bearing,
          pitch: v.pitch,
        });
      });
      return () => cancelAnimationFrame(id);
    } catch {
      warn("Invalid shared view. Using default settings.");
    }
    // Restore a validated view only on initial load.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [map]);
  const featureInfo = feature && (
    <details open className="feature-info">
      <summary>
        {feature.properties?.station_id ??
          feature.properties?.name ??
          feature.properties?.class ??
          "Feature"}{" "}
        · {feature.properties?.layer}
      </summary>
      {Object.entries(feature.properties ?? {})
        .filter(([k]) =>
          [
            "mean_depth_mbgl",
            "observation_span",
            "level",
            "class",
            "subclass",
            "attribution",
            "height",
            "district",
            "valid_px",
            "median_vel_mmyr",
            "note",
            "scope",
          ].includes(k),
        )
        .map(([k, v]) => (
          <p key={k}>
            {k.replaceAll("_", " ")} · {String(v)}
          </p>
        ))}
      <button onClick={() => save("feature.geojson", feature)}>
        Feature GeoJSON
      </button>
    </details>
  );
  return (
    <>
      <div className="lab-tools" role="group" aria-label="Map tools">
        {(Object.keys(panels) as Panel[]).map((name) => {
          const Icon = panels[name];
          return (
            <button
              key={name}
              aria-pressed={panel === name}
              disabled={!available && !["Map", "Share"].includes(name)}
              onClick={() => tab(panel === name ? null : name)}
            >
              <Icon size={15} />
              {name}
            </button>
          );
        })}
      </div>
      {problem && (
        <button
          className="map-warning"
          onClick={() => {
            warn("");
            if (problem.includes("source")) {
              change("Grid");
              toggle(["extent"]);
            }
          }}
        >
          {problem} ×
        </button>
      )}
      {panel && (
        <section className="lab-panel" aria-label={panel + " tools"}>
          <div className="lab-heading">
            <b>
              {
                {
                  Map: "Map and context",
                  Measure: "Native measurements",
                  History: "Displacement history",
                  Clusters: "LOS clusters",
                  Share: "Share and export",
                }[panel]
              }
            </b>
            <button aria-label="Close tools" onClick={() => tab(null)}>
              <X size={16} />
            </button>
          </div>
          <div className="lab-content" key={panel}>
            {panel === "Map" && (
              <>
                <label className="tool-row">
                  Basemap
                  <select
                    aria-label="Basemap"
                    value={base}
                    onChange={(e) => {
                      change(e.target.value as Base);
                      warn("");
                    }}
                  >
                    {bases.map((b) => (
                      <option key={b}>{b}</option>
                    ))}
                  </select>
                </label>
                <input
                  type="search"
                  aria-label="Find city"
                  value={place}
                  placeholder="Find a study city"
                  onChange={(e) => search(e.target.value)}
                />
                <div className="tool-row">
                  {cities
                    .filter((c) =>
                      c.name.toLowerCase().includes(place.trim().toLowerCase()),
                    )
                    .map((c) => (
                      <button
                        key={c.cityId}
                        aria-pressed={city === c.cityId}
                        onClick={() => {
                          setCity(c.cityId);
                          search("");
                          map.flyTo({
                            center: [c.centerLatLon[1], c.centerLatLon[0]],
                            zoom: c.zoom,
                          });
                        }}
                      >
                        {c.name}
                      </button>
                    ))}
                </div>
                {place &&
                  !cities.some((c) =>
                    c.name.toLowerCase().includes(place.trim().toLowerCase()),
                  ) && <p>No matching study city.</p>}
                <div className="tool-row">
                  <button
                    disabled={!available}
                    onClick={() =>
                      study &&
                      map.fitBounds(study, {
                        padding: mapPadding(map),
                        duration: 0,
                      })
                    }
                  >
                    Fit dataset
                  </button>
                  <button
                    aria-label="Rotate west"
                    onClick={() => map.rotateTo(map.getBearing() - 30)}
                  >
                    −30°
                  </button>
                  <button onClick={() => map.resetNorthPitch()}>North</button>
                  <button
                    aria-label="Rotate east"
                    onClick={() => map.rotateTo(map.getBearing() + 30)}
                  >
                    +30°
                  </button>
                </div>
                <b>Context overlays</b>
                <div className="overlay-list">
                  {overlays.map((id) => (
                    <button
                      key={id}
                      disabled={
                        (id === "extent" && !available) ||
                        (id === "wells" && city !== "delhi_ncr")
                      }
                      aria-pressed={flags.includes(id)}
                      onClick={() =>
                        toggle(
                          flags.includes(id)
                            ? flags.filter((x) => x !== id)
                            : [...flags, id],
                        )
                      }
                    >
                      {options[id]}
                    </button>
                  ))}
                </div>
                {featureInfo}
                <p>
                  Dashed white rectangle marks the image envelope. Only
                  masked-in pixels carry measurements. Click features to
                  inspect. Zoom in for street detail.
                </p>
                {city === "delhi_ncr" && (
                  <p>
                    CGWB via NWIC NWDP · 16 archived wells, depth in metres
                    below ground. Dates vary by station. Geographic overlap
                    implies neither causation nor risk.
                  </p>
                )}
                <p>
                  {city === "delhi_ncr" &&
                    "geoBoundaries 2021 · DataMeet wards (date unspecified). "}
                  OSM features vary by zoom, vintage unknown. Terrain is shaded
                  relief from AWS Terrain Tiles, not deformation.
                </p>
                <a
                  href="/data/attribution_licenses.json"
                  target="_blank"
                  rel="noreferrer"
                >
                  Dataset licences ↗
                </a>
              </>
            )}
            {panel === "Measure" && release && meta && provenance && (
              <>
                <div className="tool-row">
                  {tools.map((t) => (
                    <button
                      key={t}
                      aria-pressed={tool === t}
                      onClick={() => begin(t)}
                    >
                      {t}
                    </button>
                  ))}
                </div>
                <form
                  className="tool-row"
                  onSubmit={(e) => {
                    e.preventDefault();
                    try {
                      const xy = readCoordinates(entry);
                      if (tool || vertex !== null) {
                        add(xy);
                        map.panTo(xy);
                      } else measure(point(xy), true);
                    } catch (e) {
                      say((e as Error).message);
                    }
                  }}
                >
                  <input
                    aria-label="Latitude, longitude"
                    value={entry}
                    onChange={(e) => input(e.target.value)}
                    placeholder="Latitude, longitude"
                  />
                  <button>{tool || vertex !== null ? "Add" : "Locate"}</button>
                </form>
                {tool || vertex !== null ? (
                  <p>
                    {vertex !== null
                      ? "Choose new position for vertex " + (vertex + 1)
                      : tool === "Rectangle"
                        ? "Select two opposite corners."
                        : tool === "Point"
                          ? "Select a location."
                          : nodes.length +
                            " vertices · " +
                            fmt(lengthKm(nodes), 3) +
                            " km"}
                  </p>
                ) : (
                  !result && !busy && <p>{guidance}</p>
                )}
                <div className="tool-row">
                  {nodes.length > 0 && (
                    <button onClick={() => edit(nodes.slice(0, -1))}>
                      Undo
                    </button>
                  )}
                  {tool === "Polygon" && (
                    <button
                      disabled={nodes.length < 3}
                      onClick={() => measure(polygon(nodes))}
                    >
                      Finish polygon
                    </button>
                  )}
                  {tool === "Distance" && nodes.length > 1 && (
                    <button
                      onClick={() =>
                        save("distance.geojson", {
                          type: "Feature",
                          geometry: { type: "LineString", coordinates: nodes },
                          properties: { km: lengthKm(nodes) },
                        })
                      }
                    >
                      Save line
                    </button>
                  )}
                  {shape && (
                    <select
                      aria-label="Edit vertex"
                      value={vertex ?? ""}
                      onChange={(e) =>
                        setVertex(
                          e.target.value === "" ? null : +e.target.value,
                        )
                      }
                    >
                      <option value="">Edit vertex</option>
                      {coordinates(shape).map((p, i) => (
                        <option key={i} value={i}>
                          {i + 1} · {fmt(p[1], 5)}, {fmt(p[0], 5)}
                        </option>
                      ))}
                    </select>
                  )}
                  <button
                    onClick={() => {
                      clear();
                      setPin(null);
                    }}
                  >
                    Clear
                  </button>
                  <label className="lab-file">
                    Import GeoJSON
                    <input
                      type="file"
                      accept=".json,.geojson"
                      aria-label="Import GeoJSON"
                      onChange={async (e) => {
                        const f = e.target.files?.[0];
                        e.target.value = "";
                        if (!f) return;
                        if (f.size > 1e6) {
                          say("Use a GeoJSON file up to 1 MB.");
                          return;
                        }
                        try {
                          measure(JSON.parse(await f.text()), true);
                        } catch {
                          say("Unreadable GeoJSON.");
                        }
                      }}
                    />
                  </label>
                </div>
                {shape && !result && !busy && (
                  <button onClick={() => measure(shape)}>
                    Retry measurement
                  </button>
                )}
                {result && (
                  <Report
                    release={release}
                    grid={grid}
                    result={result}
                    pin={pin}
                    setPin={setPin}
                  />
                )}
                {featureInfo}
                <p>
                  {provenance.source} · {meta.epoch_start} – {meta.epoch_end} ·
                  stable reference {meta.reference_latlon.join(", ")}. Positive
                  toward satellite. Single-track LOS only.
                </p>
              </>
            )}
            {panel === "History" && meta && (
              <>
                {grid && (
                  <button
                    aria-pressed={frameOn}
                    onClick={() => setHistory(!frameOn)}
                  >
                    {frameOn ? "Show annual layers" : "Show displacement"}
                  </button>
                )}
                {(frameOn || !grid) && (
                  <History
                    run={meta.run_id}
                    grid={grid}
                    frame={frame}
                    setFrame={setFrame}
                    area={area}
                  />
                )}
              </>
            )}
            {panel === "Clusters" && meta && (
              <>
                <p>
                  {meta.city_id} B0 · 8-connected valid pixels of one sign with
                  |LOS| above the threshold. Default{" "}
                  {meta.hotspot_rule.threshold_basis}. Exploratory clusters do
                  not establish risk or vertical motion.
                </p>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    list([]);
                    focus(null);
                    submit({ threshold: +threshold, minimum: +minimum });
                  }}
                >
                  <label className="tool-row">
                    Threshold · mm/yr
                    <input
                      type="number"
                      min="1"
                      max="100"
                      step="any"
                      required
                      value={threshold}
                      onChange={(e) => limit(e.target.value)}
                    />
                  </label>
                  <label className="tool-row">
                    Minimum pixels
                    <input
                      type="number"
                      min={meta.hotspot_rule.min_cluster_pixels}
                      required
                      value={minimum}
                      onChange={(e) => count(e.target.value)}
                    />
                  </label>
                  <div className="tool-row">
                    <button disabled={busy}>Find clusters</button>
                    <button
                      type="button"
                      onClick={() => {
                        list([]);
                        focus(null);
                        say("");
                        limit(String(meta?.hotspot_rule.threshold_mmyr ?? ""));
                        count(
                          String(meta?.hotspot_rule.min_cluster_pixels ?? ""),
                        );
                      }}
                    >
                      Reset
                    </button>
                  </div>
                </form>
                <p>
                  Scans this release’s native tiles. Orange away · cyan toward.
                  {meta.overlay_urls.hotspotsGeojson
                    ? " Published outlines are simplified separately."
                    : " No published outlines for this release."}
                </p>
                {group && (
                  <>
                    <select
                      aria-label="Inspect cluster"
                      value={group.id}
                      onChange={(e) =>
                        chooseGroup(
                          groups.find((c) => c.id === +e.target.value)!,
                        )
                      }
                    >
                      {groups.map((g, i) => (
                        <option key={g.id} value={g.id}>
                          {i + 1} · {g.sign < 0 ? "Away" : "Toward"} · {g.count}{" "}
                          pixels
                        </option>
                      ))}
                    </select>
                    <b>
                      Peak {fmt(group.peak)} mm/yr · {fmt(group.areaKm2, 4)} km²
                    </b>
                    <p>
                      Mean {fmt(group.mean)}, median {fmt(group.median)} mm/yr ·{" "}
                      {group.count} pixels · |LOS| &gt; {group.threshold} mm/yr
                      · ≥ {group.minimum} pixels
                    </p>
                    <div className="tool-row">
                      <button onClick={() => chooseGroup(group)}>
                        Zoom to peak
                      </button>
                      <button
                        onClick={() =>
                          save("cluster.geojson", {
                            type: "Feature",
                            geometry: group.geometry,
                            properties: {
                              ...provenance,
                              ...group,
                              geometry: undefined,
                            },
                          })
                        }
                      >
                        Export boundary
                      </button>
                    </div>
                  </>
                )}
              </>
            )}
            {panel === "Share" && (
              <>
                <p>
                  Include the camera, city, layer settings, selected geometry
                  and dates. Anyone with the link can read the coordinates.
                </p>
                <div className="tool-row">
                  <button
                    onClick={async () => {
                      const url = share();
                      if (!url) return;
                      showLink(url);
                      try {
                        await navigator.clipboard.writeText(url);
                        say("Link copied.");
                      } catch {
                        say("Select and copy the link below.");
                      }
                    }}
                  >
                    Copy map link
                  </button>
                  <button
                    onClick={() => {
                      const url = share();
                      if (!url) return;
                      try {
                        localStorage.setItem(storage, url);
                        bookmark(url);
                        say("Bookmark saved on this device.");
                      } catch {
                        say("Local storage unavailable.");
                      }
                    }}
                  >
                    Bookmark
                  </button>
                  {saved && (
                    <button
                      onClick={() => {
                        const url = new URL(saved, location.origin);
                        if (
                          url.origin === location.origin &&
                          url.pathname === "/deformation"
                        )
                          location.assign(url.href);
                      }}
                    >
                      Restore view
                    </button>
                  )}
                </div>
                {link && (
                  <input
                    readOnly
                    aria-label="Map link"
                    onFocus={(e) => e.target.select()}
                    value={link}
                  />
                )}
                <p>
                  PNG includes scale, legend, bounds, attribution and run.
                  Export uses Grid without third-party map tiles.
                </p>
                {!noTiles ? (
                  <button
                    onClick={() => {
                      change("Grid");
                      toggle(
                        flags.filter((f) => f === "extent" || f === "wells"),
                      );
                    }}
                  >
                    Switch to export grid
                  </button>
                ) : (
                  <button
                    disabled={!available}
                    onClick={() =>
                      exportMap(
                        release!,
                        map,
                        layers,
                        frameOn ? frame : null,
                        grid?.dates ?? [],
                        () => say("Map not ready. Wait for layers and retry."),
                      )
                    }
                  >
                    Save map PNG
                  </button>
                )}
                {result && (
                  <button onClick={() => tab("Measure")}>
                    Measurement exports
                  </button>
                )}
              </>
            )}
            {busy && <p role="status">Reading verified native pixels…</p>}
            {message && <p role="status">{message}</p>}
          </div>
        </section>
      )}
      {frameOn && (
        <button className="date-caption" onClick={() => tab("History")}>
          {frame.compare >= 0 && grid.dates[frame.compare] + " | "}
          {grid.dates[frame.index]} · LOS mm
        </button>
      )}
      <div className="source-credit">
        {base === "Graphite" && "Esri, HERE, Garmin, OSM · "}
        {base === "Satellite" && (
          <>
            <a href="https://maps.eox.at" target="_blank" rel="noreferrer">
              Sentinel-2 cloudless by EOX IT Services GmbH
            </a>{" "}
            · modified Copernicus 2016–17 ·{" "}
            <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>{" "}
            ·{" "}
          </>
        )}
        {base === "Terrain" && (
          <a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md">
            AWS Terrain Tiles · sources
          </a>
        )}
        {usesOSM(base, flags) && (
          <>
            <a href="https://openfreemap.org/">OpenFreeMap</a> ·{" "}
            <a href="https://openmaptiles.org/">OpenMapTiles</a> ·{" "}
            <a href="https://www.openstreetmap.org/copyright">
              © OpenStreetMap
            </a>{" "}
            ·{" "}
          </>
        )}
        {flags.includes("wells") && "CGWB/NWIC · "}
        <a
          href="/data/attribution_licenses.json"
          target="_blank"
          rel="noreferrer"
        >
          Sentinel-1 · credits
        </a>
      </div>
    </>
  );
}
