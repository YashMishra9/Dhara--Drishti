"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Database,
  BookOpen,
  MapPinned,
  ChartNoAxesCombined,
  LayoutDashboard,
  ScanLine,
  Menu,
  PanelLeft,
  Moon,
  Sun,
  MapPin,
  MessagesSquare,
  ChevronRight,
  ArrowUpRight,
  Cpu,
  Scale,
  Settings,
} from "lucide-react";
import { LogoMark } from "@/components/ui/logo-mark";
import { Button, Segments, Dialog } from "@/components/ui/controls";
import { useReadingMode } from "@/lib/mode-context";
import { useChatContext } from "@/lib/chat/chat-context";
import { useWorkspace } from "./app-shell";
import { useState } from "react";

const items = [
  { href: "/dashboard", name: "Dashboard", icon: LayoutDashboard },
  { href: "/deformation", name: "Movement map", icon: MapPinned },
  { href: "/compare", name: "City comparison", icon: Scale },
  { href: "/interferometry", name: "Interferometry", icon: ScanLine },
  { href: "/experiments", name: "Experiments", icon: ChartNoAxesCombined },
  { href: "/processing", name: "Processing", icon: Cpu },
  { href: "/data", name: "Data catalogue", icon: Database },
  { href: "/settings", name: "Settings & saved", icon: Settings },
  { href: "/about", name: "Methodology", icon: BookOpen },
];
function Brand() {
  return (
    <Link href="/" aria-label="Dhara-Drishti home" className="brand">
      <LogoMark className="h-8 w-8 text-accent shrink-0" />
      <span>Dhara-Drishti</span>
    </Link>
  );
}
export function TopNav({
  folded,
  toggle,
}: {
  folded: boolean;
  toggle: () => void;
}) {
  const path = usePathname();
  const router = useRouter();
  const { city, setCity, light, toggleTheme } = useWorkspace();
  const { setOpen, isOpen } = useChatContext();
  const { mode, setMode } = useReadingMode();
  const [mobile, setMobile] = useState(false);
  const modes = (
    <Segments
      label="Reading mode"
      options={["basic", "advanced"] as const}
      value={mode}
      change={setMode}
    />
  );
  const theme = (
    <Button
      className="icon"
      aria-label={light ? "Use dark theme" : "Use light theme"}
      title="Switch theme"
      onClick={toggleTheme}
    >
      {light ? <Moon /> : <Sun />}
    </Button>
  );
  const nav = (
    <nav aria-label="Workspace">
      {items.map(({ href, name, icon: Icon }, i) => (
        <div key={href}>
          {(i === 0 || i === 3 || i === 7) && (
            <div className="navgroup">
              {i === 0 ? "Explore" : i === 3 ? "Analysis" : "Resources"}
            </div>
          )}
          <Link
            aria-current={path === href ? "page" : undefined}
            title={name}
            aria-label={name}
            href={href}
            onClick={() => setMobile(false)}
          >
            <Icon />
            <span>{name}</span>
          </Link>
        </div>
      ))}
    </nav>
  );
  const mobileNav = (
    <>
      <Button
        className="icon mobile-toggle"
        aria-label="Open navigation"
        onClick={() => setMobile(true)}
      >
        <Menu />
      </Button>
      {mobile && (
        <Dialog
          className="mobile-nav"
          title="Dhara-Drishti"
          close={() => setMobile(false)}
        >
          {nav}
          <div className="my-6">{modes}</div>
          <Link className="control" onClick={() => setMobile(false)} href="/">
            Project home
          </Link>
        </Dialog>
      )}
    </>
  );
  if (path === "/")
    return (
      <header className="public-nav">
        <Brand />
        <div className="hidden md:flex gap-8 text-sm text-soft">
          <Link href="/deformation">Movement map</Link>
          <Link href="/about">Methodology</Link>
          <Link href="/data">Data catalogue</Link>
        </div>
        <div className="flex items-center gap-2">
          {theme}
          <Link
            className="control primary hidden sm:inline-flex"
            href="/dashboard"
          >
            Dashboard <ArrowUpRight />
          </Link>
          {mobileNav}
        </div>
      </header>
    );
  return (
    <>
      <aside className="rail">
        <Brand />
        {nav}
        <div className="mt-auto">
          <a
            className="rail-link"
            aria-label="Project repository"
            href="https://github.com/YashMishra9/Dhara--Drishti"
          >
            <ArrowUpRight />
            <span>GitHub repository</span>
          </a>
          <div className="rail-detail">
            <span className="text-accent">Sentinel-1</span>
            <br />
            InSAR research platform
          </div>
        </div>
      </aside>
      <header className="topbar">
        {mobileNav}
        <Link href="/" className="mobile-brand" aria-label="Dhara-Drishti home">
          <LogoMark className="h-7 w-7 text-accent" />
        </Link>
        <Button
          className="icon desktop-toggle"
          aria-label={folded ? "Expand sidebar" : "Collapse sidebar"}
          onClick={toggle}
        >
          <PanelLeft />
        </Button>
        <div className="crumb">
          <span className="hidden xl:inline">Workspace</span>
          <ChevronRight className="hidden xl:inline" size={14} />
          <strong>{items.find((i) => i.href === path)?.name}</strong>
        </div>
        <div className="flex items-center gap-2 ml-auto">
          <label className="city-picker" title="Choose a study region">
            <MapPin size={15} />
            <select
              aria-label="Study region"
              value={["/dashboard", "/deformation"].includes(path) ? city : ""}
              onChange={(e) => {
                setCity(e.target.value as typeof city);
                if (!["/dashboard", "/deformation"].includes(path))
                  router.push("/deformation");
              }}
            >
              <option disabled value="">
                Open map
              </option>
              <option value="delhi_ncr">Delhi NCR</option>
              <option value="ahmedabad">Ahmedabad</option>
              <option value="kolkata">Kolkata</option>
            </select>
          </label>
          <div className="hidden md:block">{modes}</div>
          {theme}
          <Button
            className="ask"
            aria-expanded={isOpen}
            aria-label="Ask Dhara"
            onClick={() => setOpen(!isOpen)}
          >
            <MessagesSquare />
            <span className="hidden sm:inline">Ask Dhara</span>
          </Button>
        </div>
      </header>
    </>
  );
}
