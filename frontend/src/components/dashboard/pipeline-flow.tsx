"use client";

import { useState } from "react";
import { Check, ChevronRight, Clock, ShieldAlert } from "lucide-react";
import type { PipelineStageRecord } from "@/lib/data/types";
import { cn, formatDuration } from "@/lib/utils";
import { SectionHeader, StatusIndicator } from "@/components/ui/badge";

export function PipelineFlow({ stages }: { stages: PipelineStageRecord[] }) {
  const defaultSelected = stages.find((s) => s.status === "Running")?.id ?? stages[0].id;
  const [selectedId, setSelectedId] = useState<string>(defaultSelected);
  const selected = stages.find((s) => s.id === selectedId) ?? stages[0];
  const completedCount = stages.filter((s) => s.status === "Completed").length;
  const runningCount = stages.filter((s) => s.status === "Running").length;
  const otherCount = stages.length - completedCount - runningCount;

  return (
    <section
      aria-label="Eight-step InSAR processing workflow"
      className="space-y-6 rounded-[28px] border border-white/[0.08] bg-[#191a17] p-6 sm:p-9"
    >
      <SectionHeader
        eyebrow="Shared Processing Flow"
        title="How Raw Satellite Data Becomes a Movement Map"
        subtitle="One unified pipeline powers both our full-quality baseline and faster speed tests. Click any step below to compare the initial 2-date check with the full 61-date Delhi run."
        action={
          <div className="flex flex-wrap items-center gap-4 text-xs text-[#9a9c93]">
            <span className="inline-flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-[#6ed491]" />
              {completedCount} Completed
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-[#f5c527]" />
              {runningCount} Active
            </span>
            {otherCount > 0 && (
              <span className="inline-flex items-center gap-1.5">
                <span className="h-1.5 w-1.5 rounded-full bg-[#7e8078]" />
                {otherCount} Queued
              </span>
            )}
          </div>
        }
      />

      {/* Horizontal Stepper Track */}
      <div className="overflow-x-auto pb-2">
        <div className="relative flex min-w-[860px] items-start justify-between gap-2 pt-1">
          <div
            aria-hidden="true"
            className="absolute left-6 right-6 top-5 h-px bg-white/[0.08]"
          />
          {stages.map((stage) => {
            const active = stage.id === selected.id;
            return (
              <button
                key={stage.id}
                type="button"
                onClick={() => setSelectedId(stage.id)}
                className={cn(
                  "group relative flex flex-1 flex-col items-start rounded-2xl px-3 py-2 text-left transition-colors focus:outline-none",
                  active ? "bg-white/[0.05]" : "hover:bg-white/[0.025]"
                )}
              >
                <div className="relative z-10 flex items-center gap-2">
                  <span
                    className={cn(
                      "flex h-7 w-7 items-center justify-center rounded-full border font-mono text-[11px]",
                      stage.status === "Completed" &&
                        "border-[#6ed491]/50 bg-[#1a241c] text-[#6ed491]",
                      stage.status === "Running" &&
                        "border-[#f5c527]/70 bg-[#2b2512] text-[#f5c527]",
                      (stage.status === "Pending" || stage.status === "Not Yet Validated") &&
                        "border-white/[0.15] bg-[#232420] text-[#9a9c93]",
                      active && "ring-2 ring-[#f5c527]/50"
                    )}
                  >
                    {stage.status === "Completed" ? (
                      <Check className="h-3.5 w-3.5" />
                    ) : stage.status === "Running" ? (
                      <span className="h-2 w-2 rounded-full bg-[#f5c527]" />
                    ) : stage.status === "Not Yet Validated" ? (
                      <ShieldAlert className="h-3.5 w-3.5" />
                    ) : (
                      <Clock className="h-3.5 w-3.5" />
                    )}
                  </span>
                  <span className="font-mono text-[11px] text-[#7e8078]">{stage.moduleId}</span>
                </div>

                <div
                  className={cn(
                    "mt-3 text-[13px] font-medium leading-tight",
                    active ? "text-[#f5c527]" : "text-[#e5e6df] group-hover:text-white"
                  )}
                >
                  {stage.shortName}
                </div>
                <div className="mt-1 font-mono text-[11px] text-[#8e9088]">
                  {stage.status === "Completed" && stage.measuredWallSec
                    ? formatDuration(stage.measuredWallSec)
                    : stage.status === "Running"
                    ? "Active (Multi-City)"
                    : stage.status}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Selected Stage Split Inspection */}
      <div className="grid grid-cols-1 gap-6 border-t border-white/[0.08] pt-6 lg:grid-cols-12">
        <div className="space-y-2.5 lg:col-span-5">
          <div className="flex flex-wrap items-center gap-3">
            <span className="font-mono text-xs text-[#f5c527]">
              Step 0{selected.order} · {selected.moduleId} ({selected.architectureId})
            </span>
            <StatusIndicator status={selected.status} />
          </div>
          <h3 className="text-lg font-semibold text-white">{selected.name}</h3>
          <p className="text-sm leading-relaxed text-[#b7b9b2]">{selected.summary}</p>
          <div className="flex flex-wrap gap-x-4 gap-y-1 pt-1 text-xs text-[#8e9088]">
            <span>
              Maintained by: <strong className="font-medium text-white">{selected.owner}</strong>
            </span>
            {selected.measuredWallSec !== undefined && (
              <span className="font-mono">Time {formatDuration(selected.measuredWallSec)}</span>
            )}
            {selected.peakRssGb !== undefined && (
              <span className="font-mono">Peak RAM {selected.peakRssGb.toFixed(2)} GB</span>
            )}
            {selected.diskFootprintGb !== undefined && (
              <span className="font-mono">Disk {selected.diskFootprintGb.toFixed(2)} GB</span>
            )}
          </div>
        </div>

        <div className="grid grid-cols-1 gap-6 border-t border-white/[0.07] pt-5 sm:grid-cols-2 lg:col-span-7 lg:border-l lg:border-t-0 lg:pl-7 lg:pt-0">
          <div>
            <div className="text-xs font-medium text-[#8e9088]">
              Early Check (2–3 Observation Dates)
            </div>
            <p className="mt-1.5 text-xs leading-relaxed text-[#b7b9b2]">{selected.ph02Status}</p>
          </div>
          <div>
            <div className="text-xs font-medium text-white">
              Full Delhi Baseline (61 Dates)
            </div>
            <p className="mt-1.5 text-xs leading-relaxed text-[#e5e6df]">{selected.ph04Status}</p>
          </div>
          {selected.details.length > 0 && (
            <div className="space-y-1.5 border-t border-white/[0.07] pt-3.5 sm:col-span-2">
              {selected.details.map((d) => (
                <div key={d} className="flex items-start gap-2 text-xs text-[#9a9c93]">
                  <ChevronRight className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#f5c527]" />
                  <span>{d}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </section>
  );
}
