"use client";
import {
  CalendarDays,
  Layers,
  Grid3X3,
  ArrowDownRight,
  Download,
  Info,
  Expand,
} from "lucide-react";
import Link from "next/link";
import { releaseFor } from "@/lib/data/releases";
import { useWorkspace } from "@/components/layout/app-shell";
import { Hint } from "@/components/ui/controls";
import type { CityProfile, DelhiB0RasterMeta } from "@/lib/data/types";
export function Overview({
  cities,
  raster,
  pairs,
}: {
  cities: CityProfile[];
  raster: DelhiB0RasterMeta;
  pairs: number;
}) {
  const { city } = useWorkspace();
  const current = cities.find((c) => c.cityId === city)!;
  const release = releaseFor(city);
  if (release) {
    raster = release.meta;
    pairs = release.pair_count;
  }
  const stats = raster.summary_stats;
  const isDelhi = city === "delhi_ncr";
  return (
    <div className="overview">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1>{isDelhi ? "Ground movement" : current.name}</h1>
          <p className="mt-2 text-muted text-sm">
            {isDelhi
              ? "Southwest Delhi NCR · 3 Jan 2021 – 24 Dec 2022 · Sentinel-1"
              : release
                ? raster.geometry +
                  " · " +
                  raster.epoch_start +
                  " – " +
                  raster.epoch_end
                : current.status}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Link href="/deformation" className="control">
            <Expand />
            Map workspace
          </Link>
          {isDelhi && (
            <a
              className="control primary"
              href="/downloads/dhara_drishti_delhi_ncr_brief.pdf"
              download
            >
              <Download />
              Delhi brief
            </a>
          )}
        </div>
      </div>
      {release && !isDelhi && (
        <p className="mt-2 text-sm text-soft">{raster.validation_disclaimer}</p>
      )}
      {release && (
        <div className="metrics surface">
          {[
            {
              label: "Observation dates",
              val: raster.epoch_count,
              icon: CalendarDays,
              hint: "Distinct dates with usable Sentinel-1 observations.",
            },
            {
              label: "Interferograms",
              val: pairs,
              icon: Layers,
              hint: "Pairs of satellite observations used in the baseline.",
            },
            {
              label: "Valid pixels",
              val: stats.valid_pixel_count.toLocaleString("en-US"),
              icon: Grid3X3,
              hint: "Pixels retained after the quality mask.",
            },
            {
              label: "Minimum LOS rate",
              val: stats.velocity_min_mmyr.toFixed(2),
              unit: "mm/yr",
              icon: ArrowDownRight,
              hint: "The most negative measured rate along the radar line of sight. Negative means away from the satellite.",
            },
          ].map(({ label, val, unit, icon: Icon, hint }) => (
            <div key={label}>
              <Icon className="text-accent" size={18} />
              <span>
                {label}{" "}
                <Hint text={hint}>
                  <Info size={13} />
                </Hint>
              </span>
              <b>
                {val} <small>{unit}</small>
              </b>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function PilotRecord({ children }: { children: React.ReactNode }) {
  const { city } = useWorkspace();
  const release = releaseFor(city);
  if (city === "delhi_ncr") return children;
  if (!release) return null;
  return (
    <section className="surface p-5">
      <h2>Processing record · {release.meta.run_id}</h2>
      <p>{release.meta.validation_disclaimer}</p>
      <Link href="/data" className="control">
        Release assets and checksums
      </Link>
    </section>
  );
}
