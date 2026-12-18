"use client";

import { useEffect, useState, useRef } from "react";
import {
  GripVertical,
  Maximize2,
  Minimize2,
  RotateCcw,
  SplitSquareHorizontal,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import type { InterferogramPreviewLayer } from "@/lib/data/types";
import { Dialog, Button, Select } from "@/components/ui/controls";
import { formatNumber } from "@/lib/utils";

const COLORBAR_GRADIENTS: Record<InterferogramPreviewLayer["id"], string> = {
  wrapped:
    "linear-gradient(90deg, #2f1436, #7a2978, #c7645c, #e2d9d2, #5f86b8, #2a2f71, #2f1436)",
  coherence:
    "linear-gradient(90deg, #440154, #3b528b, #21918c, #5ec962, #fde725)",
  unwrapped:
    "linear-gradient(90deg, #053061, #4393c3, #f7f7f7, #d6604d, #67001f)",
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
  onViewStateChange?: (state: {
    activeLayer: InterferogramPreviewLayer["id"];
    compareMode: boolean;
  }) => void;
}) {
  const [activeId, setActiveId] =
    useState<InterferogramPreviewLayer["id"]>("wrapped");
  const [compareMode, setCompareMode] = useState(true);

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
    layers.find(
      (l) => l.id === compareSecondaryId && l.id !== primaryLayer.id,
    ) ??
    layers.find((l) => l.id !== primaryLayer.id) ??
    layers[0];
  const secondaryLayer = resolvedSecondary;

  function handleReset() {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  }

  const frame = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const node = frame.current;
    if (!node) return;
    const wheel = (e: WheelEvent) => {
      if (!e.ctrlKey) return;
      e.preventDefault();
      setZoom((v) =>
        Math.max(1, Math.min(4, v + (e.deltaY < 0 ? 0.25 : -0.25))),
      );
    };
    node.addEventListener("wheel", wheel, { passive: false });
    return () => node.removeEventListener("wheel", wheel);
  }, [fullscreen]);
  function moveSplit(e: React.PointerEvent<HTMLButtonElement>) {
    const box = frame.current!.getBoundingClientRect();
    setSplitPct(
      Math.max(
        5,
        Math.min(95, Math.round(((e.clientX - box.left) / box.width) * 100)),
      ),
    );
  }
  const visible = compareMode ? [primaryLayer, secondaryLayer] : [primaryLayer];
  const bench = (
    <div className="phase-view space-y-4">
      <div className="flex flex-wrap gap-2">
        <Button
          aria-pressed={compareMode}
          aria-label="Toggle side-by-side comparison"
          onClick={() => setCompareMode((v) => !v)}
        >
          <SplitSquareHorizontal />
          Compare
        </Button>
        <Select
          label="Primary radar layer"
          value={activeId}
          onChange={(e) =>
            handleSelectPrimary(e.target.value as typeof activeId)
          }
        >
          {layers.map((l) => (
            <option key={l.id} value={l.id}>
              {l.label}
            </option>
          ))}
        </Select>
        {compareMode && (
          <Select
            label="Comparison right layer"
            value={secondaryLayer.id}
            onChange={(e) =>
              setCompareSecondaryId(e.target.value as typeof activeId)
            }
          >
            {layers
              .filter((l) => l.id !== activeId)
              .map((l) => (
                <option key={l.id} value={l.id}>
                  vs {l.label}
                </option>
              ))}
          </Select>
        )}
      </div>
      <div className="flex items-center justify-between gap-1 flex-wrap">
        <span className="text-xs text-muted font-mono">
          {pairId} · {radarShape.join(" × ")} px
        </span>
        <div className="flex items-center gap-1">
          <Button
            className="icon"
            title="Zoom out"
            aria-label="Zoom out"
            onClick={() => setZoom((v) => Math.max(1, v - 0.5))}
          >
            <ZoomOut />
          </Button>
          <output className="text-xs font-mono w-10 text-center">
            {zoom}×
          </output>
          <Button
            className="icon"
            title="Zoom in"
            aria-label="Zoom in"
            onClick={() => setZoom((v) => Math.min(4, v + 0.5))}
          >
            <ZoomIn />
          </Button>
          <Button
            className="icon"
            title="Reset view"
            aria-label="Reset view"
            onClick={() => {
              handleReset();
              setSplitPct(50);
            }}
          >
            <RotateCcw />
          </Button>
          <Button
            className="icon"
            title="Fullscreen"
            aria-label={fullscreen ? "Exit fullscreen" : "Fullscreen viewer"}
            onClick={() => setFullscreen(!fullscreen)}
          >
            {fullscreen ? <Minimize2 /> : <Maximize2 />}
          </Button>
        </div>
      </div>
      <div
        ref={frame}
        className="relative bg-black overflow-hidden rounded-lg select-none cursor-grab active:cursor-grabbing"
        style={{
          height: fullscreen ? "60dvh" : undefined,
          aspectRatio: fullscreen ? undefined : "2.2",
          minHeight: 180,
          touchAction: zoom > 1 ? "none" : "pan-y",
        }}
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId);
          setDragging({
            startX: e.clientX,
            startY: e.clientY,
            origX: pan.x,
            origY: pan.y,
          });
        }}
        onPointerMove={(e) => {
          if (dragging) {
            const { width, height } = e.currentTarget.getBoundingClientRect();
            const clamp = (x: number, n: number) =>
              Math.max(-n * zoom * 0.45, Math.min(n * zoom * 0.45, x));
            setPan({
              x: clamp(dragging.origX + e.clientX - dragging.startX, width),
              y: clamp(dragging.origY + e.clientY - dragging.startY, height),
            });
          }
        }}
        onPointerCancel={() => setDragging(null)}
        onPointerUp={() => setDragging(null)}
      >
        {visible.map((layer, i) => (
          <div
            key={layer.id}
            className="absolute inset-0 bg-black pointer-events-none"
            style={{ clipPath: i ? `inset(0 0 0 ${splitPct}%)` : undefined }}
          >
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img
              src={layer.imagePath}
              alt={layer.label}
              draggable={false}
              className="w-full h-full object-contain"
              style={{
                transform: `translate(${pan.x}px,${pan.y}px) scale(${zoom})`,
              }}
            />
            <span className={i ? "phase-label right-2" : "phase-label left-2"}>
              {layer.id}
            </span>
          </div>
        ))}
        {compareMode && (
          <button
            type="button"
            aria-label="Drag phase divider"
            title="Drag or use arrow keys"
            className="divider"
            style={{ left: splitPct + "%" }}
            onKeyDown={(e) => {
              if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
                e.preventDefault();
                setSplitPct((v) =>
                  Math.min(
                    95,
                    Math.max(5, v + (e.key === "ArrowLeft" ? -1 : 1)),
                  ),
                );
              }
            }}
            onPointerDown={(e) => {
              e.stopPropagation();
              e.currentTarget.setPointerCapture(e.pointerId);
            }}
            onPointerMove={(e) => {
              if (e.currentTarget.hasPointerCapture(e.pointerId)) moveSplit(e);
            }}
          >
            <GripVertical size={20} />
          </button>
        )}
      </div>
      {compareMode && (
        <div className="flex items-center gap-3 text-xs">
          <span>Split view</span>
          <input
            aria-label="Compare split divider slider"
            type="range"
            min={5}
            max={95}
            value={splitPct}
            onChange={(e) => setSplitPct(Number(e.target.value))}
            className="min-w-0 flex-1"
          />
          <span className="tabular-nums">{splitPct}%</span>
        </div>
      )}
      <div className="grid sm:grid-cols-2 gap-5">
        {visible.map((layer) => (
          <div key={layer.id} className="space-y-2 text-xs">
            <strong title={layer.colormapName}>
              {layer.label} · {layer.units}
            </strong>
            <div
              className="h-2 rounded"
              style={{ background: COLORBAR_GRADIENTS[layer.id] }}
            />
            <div className="flex justify-between font-mono text-muted">
              <span>{layer.minLabel}</span>
              <span>{layer.midLabel}</span>
              <span>{layer.maxLabel}</span>
            </div>
            <p className="text-soft">{layer.description}</p>
            <p className="text-muted">{layer.stats}</p>
          </div>
        ))}
      </div>
      <p className="text-xs text-muted">
        Median coherence {medianCoh.toFixed(4)} · {formatNumber(validPixels)}{" "}
        usable pixels. Drag to pan both layers. Ctrl + scroll to zoom. Masked
        areas have no usable observation.
      </p>
    </div>
  );
  return fullscreen ? (
    <Dialog
      className="phase-dialog"
      title={"Radar comparison · " + pairId}
      close={() => setFullscreen(false)}
    >
      {bench}
    </Dialog>
  ) : (
    bench
  );
}
