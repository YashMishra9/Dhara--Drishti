"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ArrowUpRight, Menu, X } from "lucide-react";
import { cn } from "@/lib/utils";
import { LogoMark } from "@/components/ui/logo-mark";
import { useReadingMode } from "@/lib/mode-context";

export const NAV_ITEMS = [
  { href: "/dashboard", label: "Overview" },
  { href: "/interferometry", label: "Interferometry" },
  { href: "/deformation", label: "Ground Movement" },
  { href: "/experiments", label: "Experiments" },
  { href: "/data", label: "Data Catalogue" },
  { href: "/about", label: "Project Info" },
] as const;

export function TopNav({
  mobileOpen,
  onToggleMobile,
  onCloseMobile,
}: {
  mobileOpen: boolean;
  onToggleMobile: () => void;
  onCloseMobile: () => void;
}) {
  const pathname = usePathname();
  const normalized = pathname === "/" ? "/dashboard" : pathname;
  const onMap = normalized === "/deformation";
  const { mode, setMode } = useReadingMode();

  return (
    <>
      <header className="relative z-40 border-b border-white/[0.07] bg-[#121311]/95 backdrop-blur-md">
        <div className="mx-auto flex h-[68px] max-w-[1440px] items-center justify-between gap-4 px-5 lg:px-10">
          {/* Brand Identity */}
          <Link
            href="/dashboard"
            onClick={onCloseMobile}
            className="flex shrink-0 items-center gap-3 focus:outline-none"
          >
            <LogoMark className="h-8 w-8 shrink-0" />
            <div className="leading-none whitespace-nowrap">
              <div className="font-display text-xs font-extrabold uppercase tracking-[0.12em] text-[#f6f6f2]">
                Dhara-Drishti
              </div>
              <div className="mt-1 hidden font-mono text-[10px] tracking-wider text-[#8e9088] sm:block">
                DELHI NCR · GROUND MONITOR
              </div>
            </div>
          </Link>

          {/* Center Navigation Links (Single-row desktop bar) */}
          <nav
            aria-label="Primary navigation"
            className="hidden items-center gap-0.5 whitespace-nowrap lg:flex"
          >
            {NAV_ITEMS.map((item) => {
              const active = normalized === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={cn(
                    "relative inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full px-3 py-2 text-[13px] transition-colors",
                    active
                      ? "font-medium text-white"
                      : "text-[#9a9c93] hover:text-white"
                  )}
                >
                  {active && (
                    <span className="h-1.5 w-1.5 rounded-full bg-[#f5c527]" />
                  )}
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>

          {/* Right Actions: Reading Mode Switch + Status + CTA */}
          <div className="flex shrink-0 items-center gap-2.5 whitespace-nowrap">
            <div
              role="radiogroup"
              aria-label="Interface reading mode"
              title="Basic: plain language, core layers & fixed caveats. Advanced: full technical parameters, uncertainty layers, gate diagnostics & data exports."
              className="inline-flex items-center rounded-full border border-white/[0.12] bg-[#191a17] p-0.5 text-[11px]"
            >
              <button
                type="button"
                role="radio"
                aria-checked={mode === "basic"}
                onClick={() => setMode("basic")}
                className={cn(
                  "rounded-full px-2.5 py-1 font-medium transition-colors",
                  mode === "basic"
                    ? "bg-[#f5c527] font-semibold text-[#121311]"
                    : "text-[#9a9c93] hover:text-white"
                )}
              >
                Basic
              </button>
              <button
                type="button"
                role="radio"
                aria-checked={mode === "advanced"}
                onClick={() => setMode("advanced")}
                className={cn(
                  "rounded-full px-2.5 py-1 font-medium transition-colors",
                  mode === "advanced"
                    ? "bg-white font-semibold text-[#121311]"
                    : "text-[#9a9c93] hover:text-white"
                )}
              >
                Advanced
              </button>
            </div>

            <span
              title="61-date Delhi baseline complete (7.69h, B2 COMET-LiCSAR r=0.9748, Grade B multi-proxy); all 9 D3 shortcuts failed quality gate (0/9 pass); 4-point B0 scaling compiled."
              className="hidden items-center gap-1.5 whitespace-nowrap font-mono text-[11px] text-[#b7b9b2] 2xl:inline-flex"
            >
              <span className="h-1.5 w-1.5 rounded-full bg-[#6ed491]" />
              B0 GRADE B · 0/9 GATE
            </span>

            <Link
              href={onMap ? "/experiments" : "/deformation"}
              className="hidden shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full bg-white px-4 py-2 text-xs font-semibold text-[#121311] transition-colors hover:bg-[#f5c527] sm:inline-flex"
            >
              <span>{onMap ? "Benchmarks" : "Movement Map"}</span>
              <ArrowUpRight className="h-3.5 w-3.5" />
            </Link>

            <button
              type="button"
              onClick={onToggleMobile}
              aria-label={mobileOpen ? "Close menu" : "Open menu"}
              className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-white/[0.12] bg-[#1a1b18] text-[#e5e6df] hover:border-[#f5c527]/50 lg:hidden"
            >
              {mobileOpen ? <X className="h-4 w-4" /> : <Menu className="h-4 w-4" />}
            </button>
          </div>
        </div>
      </header>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-x-0 top-[68px] bottom-0 z-50 border-t border-white/[0.08] bg-[#121311] px-5 py-6 lg:hidden">
          <nav className="flex flex-col gap-1" aria-label="Mobile navigation">
            {NAV_ITEMS.map((item) => {
              const active = normalized === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  onClick={onCloseMobile}
                  className={cn(
                    "flex items-center justify-between rounded-2xl px-4 py-3.5 text-sm transition-colors",
                    active
                      ? "bg-[#1a1b18] font-medium text-[#f5c527]"
                      : "text-[#b7b9b2] hover:bg-[#1a1b18]/60 hover:text-white"
                  )}
                >
                  <span>{item.label}</span>
                  {active && <span className="h-1.5 w-1.5 rounded-full bg-[#f5c527]" />}
                </Link>
              );
            })}
          </nav>

          <div className="mt-6 border-t border-white/[0.08] pt-5">
            <Link
              href={onMap ? "/experiments" : "/deformation"}
              onClick={onCloseMobile}
              className="flex w-full items-center justify-center gap-2 rounded-full bg-[#f5c527] px-5 py-3 text-xs font-bold text-[#121311]"
            >
              <span>{onMap ? "View Experiment Benchmarks" : "Open Ground Movement Map"}</span>
              <ArrowUpRight className="h-4 w-4" />
            </Link>
            <div className="mt-4 flex items-center justify-between font-mono text-[11px] text-[#7e8078]">
              <span>Sentinel-1 Path 27 (Ascending)</span>
              <span className="text-[#f5c527]">Radar Beam (LOS) Only</span>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
