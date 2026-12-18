import Link from "next/link";
import Image from "next/image";
import {
  ArrowRight,
  ArrowUpRight,
  Satellite,
  ChartLine,
  Layers,
} from "lucide-react";
import { LogoMark } from "@/components/ui/logo-mark";
import { dharaClient } from "@/lib/data/client";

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
            Explore satellite measurements of land deformation in Southwest
            Delhi. Trace changes across two years, inspect the evidence and see
            where measurements are uncertain.
          </p>
          <div className="flex flex-wrap gap-3 mt-8">
            <Link href="/dashboard" className="control primary">
              Open dashboard <ArrowRight />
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
      <section className="journey">
        {[
          {
            icon: Satellite,
            title: "Inspect the radar",
            text: "Slow ground movement is difficult to see from the street. Compare radar phase between satellite passes and inspect signal coherence.",
            url: "/interferometry",
          },
          {
            icon: Layers,
            title: "Explore the evidence",
            text: "Multiple pairs reveal motion along the radar line of sight. Inspect a locality’s measured trend and uncertainty. Vertical motion requires additional evidence.",
            url: "/deformation",
          },
          {
            icon: ChartLine,
            title: "Compare the cost",
            text: "See how much CPU processing takes. All nine tested shortcuts missed the quality gate, so the conventional baseline remains the reference.",
            url: "/experiments",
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
