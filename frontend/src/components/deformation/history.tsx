import { useEffect, useState } from "react";
import type { Map as MapView } from "maplibre-gl";
import type { GridStatsDataset } from "./deformation-map";
import type { SelectedAreaData } from "./area-inspector-panel";

export type Frame = { index: number; compare: number; split: number };
export const firstFrame: Frame = { index: 0, compare: -1, split: 50 };
export function sampleColor(mm: number) {
  const t = Math.min(1, Math.abs(mm) / 50);
  const target = mm < 0 ? [253, 103, 56] : [29, 173, 255];
  return (
    "rgb(" + target.map((v) => Math.round(239 + (v - 239) * t)).join(",") + ")"
  );
}
// One camera and one projected centre per block for both dates. No interpolation in time or space.
export function useDates(
  map: MapView,
  grid: GridStatsDataset | null,
  frame: Frame | null,
  opacity: number,
) {
  useEffect(() => {
    if (!grid || !frame) return;
    const node = document.createElement("canvas");
    node.className = "historical-grid";
    const ctx = node.getContext("2d");
    if (!ctx) return;
    map.getCanvasContainer().appendChild(node);
    function draw() {
      if (!ctx || !frame || !grid) return;
      const { clientWidth: w, clientHeight: h } = map.getCanvas();
      if (node.width !== w || node.height !== h) {
        node.width = w;
        node.height = h;
      }
      ctx.clearRect(0, 0, w, h);
      const cut = (w * frame.split) / 100;
      const r = Math.min(6, Math.max(1.1, 2 ** (map.getZoom() - 9)));
      ctx.globalAlpha = opacity;
      for (const cell of grid.cells) {
        const { x, y } = map.project([cell[0], cell[1]]);
        if (x < 0 || x > w || y < 0 || y > h) continue;
        const i = frame.compare >= 0 && x < cut ? frame.compare : frame.index;
        const value = cell[12][i];
        if (!Number.isFinite(value)) continue;
        ctx.fillStyle = sampleColor(value * grid.series_scale);
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalAlpha = 1;
      if (frame.compare >= 0) {
        ctx.fillStyle = "#fff";
        ctx.fillRect(cut - 1, 0, 2, h);
      }
    }
    draw();
    map.on("move", draw);
    map.on("resize", draw);
    return () => {
      map.off("move", draw);
      map.off("resize", draw);
      node.remove();
    };
  }, [map, grid, frame, opacity]);
}

export function History({
  run,
  grid,
  frame,
  setFrame,
  area,
}: {
  run: string;
  grid: GridStatsDataset | null;
  frame: Frame;
  setFrame: (v: Frame) => void;
  area?: SelectedAreaData | null;
}) {
  const [playing, play] = useState(false),
    [speed, rate] = useState(2);
  const [hover, preview] = useState<number | null>(null);
  const { index, compare, split } = frame;
  const last = (grid?.dates.length ?? 1) - 1;
  useEffect(() => {
    if (!playing) return;
    if (index >= last) {
      play(false);
      return;
    }
    const id = setTimeout(
      () => setFrame({ ...frame, index: index + 1 }),
      1000 / speed,
    );
    return () => clearTimeout(id);
  }, [frame, index, playing, last, setFrame, speed]);
  if (!grid)
    return (
      <p>
        History unavailable without an archived grid for this release. Check the
        lookup status and retry.
      </p>
    );
  const dates = grid.dates,
    series = area?.seriesMeanMm;
  const choose = (i: number) => {
    play(false);
    setFrame({ ...frame, index: i });
  };
  const options = dates.map((d, i) => (
    <option key={d} value={i}>
      {d}
    </option>
  ));
  const i = hover ?? index;
  const bound = Math.max(
    1,
    ...(series ?? []).filter(Number.isFinite).map(Math.abs),
  );
  const valid =
    series?.length === dates.length &&
    series.some(Number.isFinite) &&
    dates.every((v, j) => v === area?.dates?.[j]);
  return (
    <>
      <b>Cumulative relative LOS · mm</b>
      <p>
        {dates.length} dates. Each dot is a ~{grid.cell_size_approx_m} m block
        mean; empty space has no sample and no temporal interpolation.
      </p>
      <div className="time-key" />
      <div className="flex justify-between">
        <span>≤ −50 away</span>
        <span>0</span>
        <span>≥ +50 toward</span>
      </div>
      <div className="tool-row">
        <button
          onClick={() => {
            if (index === last) choose(0);
            play(!playing);
          }}
        >
          {playing ? "Pause" : "Play"}
        </button>
        <select
          aria-label="Acquisition date"
          value={index}
          onChange={(e) => choose(+e.target.value)}
        >
          {options}
        </select>
        <select
          aria-label="Acquisitions per second"
          value={speed}
          onChange={(e) => rate(+e.target.value)}
        >
          {[1, 2, 4].map((v) => (
            <option value={v} key={v}>
              {v}/s
            </option>
          ))}
        </select>
      </div>
      <input
        type="range"
        aria-label="Epoch"
        min={0}
        max={last}
        value={index}
        onChange={(e) => choose(+e.target.value)}
      />
      <div className="flex justify-between">
        <span>{dates[0]}</span>
        {index + 1} / {last + 1}
        <span>{dates[last]}</span>
      </div>
      <label className="tool-row">
        Left date
        <select
          aria-label="Left date"
          value={compare}
          onChange={(e) => setFrame({ ...frame, compare: +e.target.value })}
        >
          <option value="-1">No comparison</option>
          {options}
        </select>
      </label>
      {compare >= 0 && (
        <label>
          Swipe boundary · {split}%
          <input
            type="range"
            aria-label="Swipe boundary"
            min="1"
            max="99"
            value={split}
            onChange={(e) => setFrame({ ...frame, split: +e.target.value })}
          />
        </label>
      )}
      {valid && series ? (
        <>
          <b>{area?.title}</b>
          <p>Archived area mean · {run}</p>
          <svg
            viewBox="0 0 264 75"
            role="img"
            aria-label="Displacement history. Use the epoch slider to read measurements."
            onPointerLeave={() => preview(null)}
            onPointerMove={(e) => {
              const b = e.currentTarget.getBoundingClientRect();
              preview(
                Math.min(
                  last,
                  Math.max(
                    0,
                    Math.round(((e.clientX - b.left) * last) / b.width),
                  ),
                ),
              );
            }}
            onClick={() => choose(i)}
          >
            <path d="M0 38H264" stroke="currentColor" opacity=".35" />
            <path
              d={series
                .map((v, j) =>
                  Number.isFinite(v)
                    ? (Number.isFinite(series[j - 1]) ? "L" : "M") +
                      [(264 * j) / last, 38 - (34 * v) / bound].join(",")
                    : "",
                )
                .join(" ")}
              fill="none"
              stroke="var(--accent)"
              strokeWidth="2"
            />
            {Number.isFinite(series[i]) && (
              <circle
                cx={(264 * i) / last}
                cy={38 - (34 * series[i]) / bound}
                r={4}
                fill="var(--amber)"
              />
            )}
          </svg>
          <output>
            {dates[i]} ·{" "}
            {Number.isFinite(series[i])
              ? series[i].toFixed(1) + " mm"
              : "NoData"}
            {compare >= 0 &&
              Number.isFinite(series[i]) &&
              Number.isFinite(series[compare]) &&
              " · Δ " +
                (series[i] - series[compare]).toFixed(1) +
                " mm vs left"}
          </output>
          <details className="mt-1 text-[11px] text-soft">
            <summary className="cursor-pointer text-ink">
              View sampled epoch table
            </summary>
            <div className="scroll mt-1 max-h-36">
              <table>
                <thead>
                  <tr>
                    <th>Date</th>
                    <th>Shift (mm)</th>
                  </tr>
                </thead>
                <tbody>
                  {dates.map((d, idx) => (
                    <tr key={d}>
                      <td className="font-mono">{d}</td>
                      <td className="font-mono">
                        {Number.isFinite(series[idx])
                          ? series[idx].toFixed(1)
                          : "—"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </>
      ) : (
        <p>No archive series for this selection. Pick a published area.</p>
      )}
      <p>
        {dates.length} observed dates. Selected area histories are separate from
        native point and drawn region statistics.
      </p>
    </>
  );
}
