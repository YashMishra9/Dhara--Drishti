import Link from "next/link";
import Image from "next/image";
import {
  ArrowRight,
  ArrowUpRight,
  MapPinned,
  Satellite,
  ScanLine,
  Search,
  Settings,
  Scale,
} from "lucide-react";
import { LogoMark } from "@/components/ui/logo-mark";
import { dharaClient } from "@/lib/data/client";
import meta from "@/data/verified/delhi_b0_raster_meta.json";

export default function HomePage() {
  const { ph04 } = dharaClient.getOverview();
  const { previews } = dharaClient.getInterferometry();
  return (
    <div className="landing">
      <section className="intro">
        <div>
          <div className="kicker text-accent flex items-center gap-2">
            <Satellite size={18} /> Sentinel-1 · India
          </div>
          <h1>
            See how the
            <br />
            ground <em>moves.</em>
          </h1>
          <p>
            Explore verified satellite measurements of land deformation across
            Southwest Delhi NCR. Search a locality or coordinates, inspect
            uncertainty, and understand study limits before interpreting rates.
          </p>
          <form
            action="/deformation"
            method="GET"
            className="mt-6 flex flex-wrap gap-2 max-w-md"
            role="search"
            aria-label="Find a monitored Delhi NCR location"
          >
            <input
              type="search"
              name="q"
              placeholder="Search locality or lat, lon (e.g. Kapashera, 28.53, 77.08)"
              aria-label="Search Delhi NCR locality or coordinates"
              className="control flex-1 min-w-[220px]"
            />
            <button type="submit" className="control">
              <Search size={15} />
              <span>Find on map</span>
            </button>
          </form>
          <div className="flex flex-wrap gap-3 mt-5">
            <Link href="/deformation" className="control primary">
              Explore map <ArrowRight />
            </Link>
            <Link href="/dashboard" className="control">
              Open dashboard
            </Link>
            <Link className="control" href="/about">
              How it works
            </Link>
          </div>
        </div>
        <Link href="/interferometry" className="radar-plate">
          <Image
            priority
            src="/previews/int_20210103_20210115.png"
            alt="Wrapped radar phase for the Delhi reference pair"
            width={1250}
            height={640}
          />
          <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-4">
            <span>Wrapped phase · Delhi NCR</span>
            <span className="font-mono text-xs text-muted">
              {previews.meta.pair_id.replace("_", " / ")}
            </span>
            <ArrowUpRight size={16} />
          </div>
        </Link>
      </section>
      <div className="proof">
        {[
          [ph04.epochCount, "Observation dates"],
          [ph04.pairCount, "Radar pairs"],
          ["2021 – 2022", "Delhi study period"],
          [ph04.validationGrade, "Multi-proxy validation"],
        ].map(([v, k]) => (
          <div key={k}>
            <b>{v}</b>
            <span>{k}</span>
          </div>
        ))}
      </div>
      <section className="surface p-5 my-6 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="font-semibold text-ink">
            Verified Map Scale &amp; Study Limits (Read Before Interpreting)
          </span>
          <span className="font-mono text-muted">
            Run {meta.run_id} · Noise floor ±{meta.sigma_stable_mmyr} mm/yr
          </span>
        </div>
        <div className="grid gap-4 md:grid-cols-2 items-center text-xs text-soft">
          <div className="space-y-1.5">
            <div
              className="h-2.5 w-full rounded-full"
              style={{
                background:
                  "linear-gradient(90deg, #b91c1c, #f97316, #e2e8f0, #38bdf8, #0284c7)",
              }}
            />
            <div className="flex justify-between font-mono text-[11px] text-muted">
              <span>≤ -40 mm/yr (Away / Sinking LOS)</span>
              <span>0 (Stable)</span>
              <span>≥ +20 mm/yr (Toward Radar)</span>
            </div>
            <div className="flex items-center gap-2 text-[11px] text-muted">
              <span className="inline-block h-2.5 w-4 rounded-sm border border-ink/30 bg-transparent" />
              <span>
                Transparent areas = Masked / NoData (coherence &lt; 0.70, never
                zero-filled)
              </span>
            </div>
          </div>
          <p className="text-xs leading-relaxed text-soft">
            Measurements capture motion along one ascending Sentinel-1 Track 27
            radar beam (not vertical ground truth) with zero overlapping
            2021–2022 GNSS stations. Across 9 tested D3 shortcuts, 0 passed the
            quality gate, so Baseline B0 remains the verified reference.
          </p>
        </div>
      </section>
      <section className="journey">
        {[
          {
            icon: MapPinned,
            title: "Compare cities",
            text: "Compare Delhi NCR, Kolkata and Ahmedabad B0 coverage, observation periods and reference points. Each city has its own relative LOS frame.",
            url: "/compare",
          },
          {
            icon: ScanLine,
            title: "Inspect the radar",
            text: "Slow ground movement is difficult to see from the street. Compare radar phase between satellite passes and inspect signal coherence.",
            url: "/interferometry",
          },
          {
            icon: Scale,
            title: "Compare the cost",
            text: "See how much CPU processing takes. All nine tested shortcuts missed the quality gate, so the conventional baseline remains the reference.",
            url: "/experiments",
          },
          {
            icon: Settings,
            title: "Saved areas & settings",
            text: "Bookmark monitored localities, track active dataset versions, configure Brief exports, and verify local/API connectivity.",
            url: "/settings",
          },
        ].map(({ icon: Icon, title, text, url }) => (
          <Link key={url} href={url}>
            <Icon className="text-accent" />
            <h2>
              {title} <ArrowUpRight size={16} />
            </h2>
            <p>{text}</p>
          </Link>
        ))}
      </section>
      <footer className="flex justify-between gap-4 flex-wrap items-center border-t border-ink/10 py-8 text-muted text-xs">
        <span className="flex gap-2 items-center">
          <LogoMark className="w-6 h-6" />
          Dhara-Drishti · EYICPS#50
        </span>
        <Link href="/data">Data sources and licences</Link>
        <a href="https://github.com/YashMishra9/Dhara--Drishti">
          GitHub repository ↗
        </a>
      </footer>
    </div>
  );
}
