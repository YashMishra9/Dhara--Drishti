"use client";

import { useEffect, useState, type WheelEvent } from "react";
import {
  Activity,
  Contrast,
  Eye,
  Maximize2,
  Minimize2,
  RotateCcw,
  SplitSquareHorizontal,
  X,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import type { InterferogramPreviewLayer } from "@/lib/data/types";
import { cn, formatNumber } from "@/lib/utils";

const COLORBAR_GRADIENTS: Record<InterferogramPreviewLayer["id"], string> = {
  wrapped:
    "linear-gradient(90deg, #2f1436, #7a2978, #c7645c, #e2d9d2, #5f86b8, #2a2f71, #2f1436)",
  coherence:
    "linear-gradient(90deg, #440154, #3b528b, #21918c, #5ec962, #fde725)",
  unwrapped:
    "linear-gradient(90deg, #053061, #4393c3, #f7f7f7, #d6604d, #67001f)",
};

const LAYER_ICONS: Record<InterferogramPreviewLayer["id"], typeof Eye> = {
  wrapped: Contrast,
  coherence: Eye,
  unwrapped: Activity,
};

const WHAT_TO_LOOK_FOR: Record<InterferogramPreviewLayer["id"], string> = {
  wrapped:
    "What to look for: Smooth repeating colour stripes (fringes) show ground height or surface shifts; speckled snowy patches usually come from farms or vegetation.",
  coherence:
    "What to look for: Bright yellow zones show paved roads and urban buildings with crisp radar consistency; dark purple zones are fields or water where signals scatter.",
  unwrapped:
    "What to look for: Instead of repeating bands, strong blue-vs-red gradients reveal relative movement or atmospheric delay smoothly across the city.",
};

export function RasterInspector({
  layers,
  pairId,
  radarShape,
  validPixels,
  medianCoh,
  onViewStateChange,
}: {
  layers: InterferogramPreviewLayer[];
  pairId: string;
  radarShape: number[];
  validPixels: number;
  medianCoh: number;
  onViewStateChange?: (state: { activeLayer: InterferogramPreviewLayer["id"]; compareMode: boolean }) => void;
}) {
  const [activeId, setActiveId] = useState<InterferogramPreviewLayer["id"]>("wrapped");
  const [compareMode, setCompareMode] = useState(false);

  useEffect(() => {
    onViewStateChange?.({ activeLayer: activeId, compareMode });
  }, [activeId, compareMode, onViewStateChange]);
  const [compareSecondaryId, setCompareSecondaryId] =
    useState<InterferogramPreviewLayer["id"]>("unwrapped");
  const [splitPct, setSplitPct] = useState(50);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [dragging, setDragging] = useState<{
    startX: number;
    startY: number;
    origX: number;
    origY: number;
  } | null>(null);
  const [fullscreen, setFullscreen] = useState(false);

  function handleSelectPrimary(nextId: InterferogramPreviewLayer["id"]) {
    setActiveId(nextId);
    if (compareSecondaryId === nextId) {
      const fallback = layers.find((l) => l.id !== nextId);
      if (fallback) setCompareSecondaryId(fallback.id);
    }
  }

  const primaryLayer = layers.find((l) => l.id === activeId) ?? layers[0];
  const resolvedSecondary =
    layers.find((l) => l.id === compareSecondaryId && l.id !== primaryLayer.id) ??
    layers.find((l) => l.id !== primaryLayer.id) ??
    layers[0];
  const secondaryLayer = resolvedSecondary;

  function handleReset() {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  }

  function handleWheel(e: WheelEvent<HTMLDivElement>) {
    e.preventDefault();
    const delta = e.deltaY < 0 ? 0.25 : -0.25;
    setZoom((z) => Math.min(4, Math.max(1, Number((z + delta).toFixed(2)))));
  }

  const bench = (
    <div className="relative flex flex-col gap-5 lg:flex-row">
      {/* Left Floating Circular Modality Rail (Dribbble Slide 3 signature) */}
      <div className="flex shrink-0 items-center gap-2.5 lg:flex-col lg:pt-12">
        {layers.map((layer) => {
          const active = layer.id === activeId;
          const Icon = LAYER_ICONS[layer.id];
          return (
            <button
              key={layer.id}
              type="button"
              onClick={() => handleSelectPrimary(layer.id)}
              title={layer.label}
              aria-label={layer.label}
              className={cn(
                "flex h-11 w-11 items-center justify-center rounded-full border transition-all",
                active
                  ? "border-ink bg-ink text-canvas shadow-lg"
                  : "border-ink/[0.12] bg-raised text-muted hover:border-accent/50 hover:text-ink"
              )}
            >
              <Icon className="h-4 w-4" />
            </button>
          );
        })}

        <button
          type="button"
          onClick={() => setCompareMode((v) => !v)}
          title={compareMode ? "Turn off side-by-side comparison" : "Compare two image layers side by side"}
          aria-label="Toggle side-by-side comparison"
          className={cn(
            "flex h-11 w-11 items-center justify-center rounded-full border transition-all",
            compareMode
              ? "border-accent bg-accent text-canvas"
              : "border-ink/[0.12] bg-raised text-muted hover:border-accent/50 hover:text-ink"
          )}
        >
          <SplitSquareHorizontal className="h-4 w-4" />
        </button>
      </div>

      {/* Main Framed Optical Gallery */}
      <div className="min-w-0 flex-1 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            {layers.map((layer) => (
              <button
                key={layer.id}
                type="button"
                onClick={() => handleSelectPrimary(layer.id)}
                className={cn(
                  "rounded-full px-3.5 py-1.5 text-xs font-medium transition-colors",
                  activeId === layer.id
                    ? "bg-accent font-semibold text-canvas"
                    : "bg-raised text-soft hover:text-ink"
                )}
              >
                {layer.label}
              </button>
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            {compareMode && (
              <select
                aria-label="Comparison right layer"
                value={compareSecondaryId}
                onChange={(e) =>
                  setCompareSecondaryId(e.target.value as InterferogramPreviewLayer["id"])
                }
                className="rounded-full border border-ink/[0.12] bg-raised px-3 py-1.5 text-xs text-ink focus:outline-none"
              >
                {layers
                  .filter((l) => l.id !== activeId)
                  .map((l) => (
                    <option key={l.id} value={l.id}>
                      vs {l.label}
                    </option>
                  ))}
              </select>
            )}

            <div className="flex items-center rounded-full border border-ink/[0.1] bg-raised px-1">
              <button
                type="button"
                onClick={() => setZoom((z) => Math.max(1, Number((z - 0.5).toFixed(2))))}
                aria-label="Zoom out"
                className="p-1.5 text-soft hover:text-ink"
              >
                <ZoomOut className="h-3.5 w-3.5" />
              </button>
              <span className="px-2 font-mono text-[11px] tabular-nums text-ink">
                {zoom.toFixed(1)}x
              </span>
              <button
                type="button"
                onClick={() => setZoom((z) => Math.min(4, Number((z + 0.5).toFixed(2))))}
                aria-label="Zoom in"
                className="p-1.5 text-soft hover:text-ink"
              >
                <ZoomIn className="h-3.5 w-3.5" />
              </button>
            </div>

            <button
              type="button"
              onClick={handleReset}
              aria-label="Reset zoom and pan"
              className="rounded-full border border-ink/[0.1] bg-raised p-2 text-soft hover:border-accent/50 hover:text-ink"
            >
              <RotateCcw className="h-3.5 w-3.5" />
            </button>

            <button
              type="button"
              onClick={() => setFullscreen((v) => !v)}
              aria-label={fullscreen ? "Exit fullscreen" : "Fullscreen viewer"}
              className="rounded-full border border-ink/[0.1] bg-raised p-2 text-soft hover:border-accent/50 hover:text-ink"
            >
              {fullscreen ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
            </button>
          </div>
        </div>

        {/* High-Contrast Dark Optical Viewport */}
        <div
          onWheel={handleWheel}
          onMouseDown={(e) =>
            setDragging({ startX: e.clientX, startY: e.clientY, origX: pan.x, origY: pan.y })
          }
          onMouseMove={(e) => {
            if (!dragging) return;
            setPan({
              x: dragging.origX + (e.clientX - dragging.startX),
              y: dragging.origY + (e.clientY - dragging.startY),
            });
          }}
          onMouseUp={() => setDragging(null)}
          onMouseLeave={() => setDragging(null)}
          className={cn(
            "relative overflow-hidden rounded-[22px] border border-ink/[0.1] bg-[#090a08] select-none",
            fullscreen ? "h-[66vh]" : "h-[380px] sm:h-[440px]",
            dragging ? "cursor-grabbing" : "cursor-grab"
          )}
        >
          <div
            className="flex h-full w-full items-center justify-center"
            style={{
              transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
              transformOrigin: "center center",
            }}
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={primaryLayer.imagePath}
              alt={primaryLayer.label}
              draggable={false}
              className="max-h-full max-w-full object-contain"
            />
          </div>

          {compareMode && (
            <>
              <div
                className="pointer-events-none absolute inset-0 overflow-hidden"
                style={{ clipPath: `inset(0 0 0 ${splitPct}%)` }}
              >
                <div
                  className="flex h-full w-full items-center justify-center"
                  style={{
                    transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                    transformOrigin: "center center",
                  }}
                >
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={secondaryLayer.imagePath}
                    alt={secondaryLayer.label}
                    draggable={false}
                    className="max-h-full max-w-full object-contain"
                  />
                </div>
              </div>
              <div
                className="pointer-events-none absolute inset-y-0 w-px bg-accent"
                style={{ left: `${splitPct}%` }}
              />
            </>
          )}

          <div className="pointer-events-none absolute bottom-3 left-3 max-w-[calc(100%-1.5rem)] truncate rounded-full bg-canvas/90 px-3 py-1 text-[11px] font-medium text-ink">
            {compareMode
              ? `${primaryLayer.label}  |  ${secondaryLayer.label}`
              : primaryLayer.label}
          </div>
          <div className="pointer-events-none hidden sm:block absolute bottom-3 right-4 rounded-full bg-canvas/90 px-3 py-1 font-mono text-[11px] text-soft">
            {radarShape[0]} × {radarShape[1]} px · drag to move · scroll to zoom
          </div>
        </div>

        {compareMode && (
          <div className="flex items-center gap-3 pt-1 text-xs">
            <span className="text-muted">Split slider</span>
            <input
              aria-label="Compare split divider slider"
              type="range"
              min={5}
              max={95}
              value={splitPct}
              onChange={(e) => setSplitPct(Number(e.target.value))}
              className="flex-1 accent-accent"
            />
            <span className="font-mono text-xs tabular-nums text-ink">{splitPct}%</span>
          </div>
        )}

        {/* Colorbar & Scientific Metadata */}
        <div className="space-y-2 pt-1">
          <div className="flex flex-wrap items-baseline justify-between gap-2 text-xs">
            <div>
              <span className="font-semibold text-ink">{primaryLayer.label}</span>
              <span className="ml-2 font-mono text-muted">({primaryLayer.units})</span>
            </div>
            <span className="font-mono text-[11px] text-accent">{primaryLayer.colormapName}</span>
          </div>
          <div
            className="h-2.5 w-full rounded-full border border-ink/[0.1]"
            style={{ background: COLORBAR_GRADIENTS[primaryLayer.id] }}
          />
          <div className="flex justify-between font-mono text-[11px] tabular-nums text-muted">
            <span>{primaryLayer.minLabel}</span>
            <span>{primaryLayer.midLabel}</span>
            <span>{primaryLayer.maxLabel}</span>
          </div>
          <div className="space-y-1.5 pt-1 text-xs text-muted">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <p>{primaryLayer.description}</p>
              <span className="font-mono text-[11px] text-ink">
                Typical coherence {medianCoh.toFixed(4)} · {formatNumber(validPixels)} usable px
              </span>
            </div>
            <p className="text-[11px] text-ink">{WHAT_TO_LOOK_FOR[primaryLayer.id]}</p>
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <>
      {bench}

      {fullscreen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/92 p-5">
          <div className="w-full max-w-6xl space-y-4 rounded-[28px] border border-ink/[0.12] bg-panel p-6">
            <div className="flex items-center justify-between border-b border-ink/[0.08] pb-3">
              <div className="font-display text-sm font-bold uppercase text-ink">
                Expanded Image View — <span className="font-mono text-accent">{pairId}</span>{" "}
                (9×3 averaging)
              </div>
              <button
                type="button"
                onClick={() => setFullscreen(false)}
                aria-label="Close fullscreen modal"
                className="rounded-full bg-raised p-2 text-soft hover:text-ink"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {bench}
          </div>
        </div>
      )}
    </>
  );
}
