"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  Bookmark,
  CheckCircle2,
  Database,
  Globe2,
  Languages,
  Moon,
  RefreshCw,
  SlidersHorizontal,
  Sun,
  Trash2,
} from "lucide-react";
import { useWorkspace } from "@/components/layout/app-shell";
import { useReadingMode } from "@/lib/mode-context";
import { useChatContext } from "@/lib/chat/chat-context";
import { dharaClient } from "@/lib/data/client";
import { Button, Segments } from "@/components/ui/controls";
import {
  loadSavedLocations,
  loadWorkspacePreferences,
  removeSavedLocation,
  saveWorkspacePreferences,
  type SavedLocationRecord,
  type WorkspacePreferences,
} from "@/lib/saved-locations";
import meta from "@/data/verified/delhi_b0_raster_meta.json";

export function SettingsView() {
  const { light, toggleTheme } = useWorkspace();
  const { mode, setMode } = useReadingMode();
  const { language, setLanguage } = useChatContext();

  const [saved, setSaved] = useState<SavedLocationRecord[]>([]);
  const [prefs, setPrefs] = useState<WorkspacePreferences>({
    preferredBriefFormat: "pdf",
  });
  const [statusMessage, setStatusMessage] = useState("");
  const [apiState, setApiState] = useState<{
    checked: boolean;
    live: boolean;
    detail: string;
  }>({
    checked: false,
    live: false,
    detail: dharaClient.hasLiveApi()
      ? `Configured (${dharaClient.apiBaseUrl})`
      : "Standalone verified archive bundle (NEXT_PUBLIC_DHARA_API_URL not set)",
  });

  useEffect(() => {
    setSaved(loadSavedLocations());
    setPrefs(loadWorkspacePreferences());
  }, []);

  async function probeApiHealth() {
    if (!dharaClient.hasLiveApi()) {
      setApiState({
        checked: true,
        live: false,
        detail:
          "Standalone Vercel/static archive mode active. Area analysis and CSV/HTML/PDF briefs run locally from verified tiles.",
      });
      return;
    }
    try {
      const h = await dharaClient.fetchHealth();
      if (!h) throw new Error("No API URL");
      setApiState({
        checked: true,
        live: true,
        detail: `Connected (${h.status} · native_tiles_ready=${String(h.native_tiles_ready)} · ${h.grid_blocks} grid blocks)`,
      });
    } catch (err) {
      setApiState({
        checked: true,
        live: false,
        detail: `API unreachable (${err instanceof Error ? err.message : "timeout"}); browser fallback remains active.`,
      });
    }
  }

  function updateFormat(next: WorkspacePreferences["preferredBriefFormat"]) {
    const updated: WorkspacePreferences = { preferredBriefFormat: next };
    setPrefs(updated);
    saveWorkspacePreferences(updated);
    setStatusMessage(`Preferred brief format saved as ${next.toUpperCase()}.`);
  }

  function clearSavedViewBookmark() {
    try {
      localStorage.removeItem("dhara-view-1");
      setStatusMessage("Cleared saved map share bookmark (dhara-view-1).");
    } catch {
      setStatusMessage("Local storage unavailable.");
    }
  }

  return (
    <div className="space-y-8">
      <header className="space-y-2 border-b border-ink/10 pb-6">
        <p className="kicker">Workspace &amp; Saved Locations</p>
        <h1 className="font-display text-2xl font-semibold text-ink sm:text-3xl">
          Settings, Preferences &amp; Dataset Watch-List
        </h1>
        <p className="max-w-3xl text-sm text-soft">
          Customize reading depth, theme, Ask Dhara response language, and
          default brief exports. Track saved locations against the active
          archived dataset release without hazard or push alerts.
        </p>
      </header>

      {statusMessage && (
        <div
          role="status"
          className="flex items-center gap-2 rounded-lg border border-accent/40 bg-accent/10 px-4 py-2.5 text-xs text-ink"
        >
          <CheckCircle2 className="h-4 w-4 text-accent" />
          <span>{statusMessage}</span>
        </div>
      )}

      {/* Interface & Export Preferences */}
      <section className="grid gap-5 md:grid-cols-2">
        <div className="surface space-y-4 p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-ink">
            <SlidersHorizontal className="h-4 w-4 text-accent" />
            <h2>Reading Mode &amp; Visual Theme</h2>
          </div>
          <div className="space-y-3 text-xs text-soft">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span>Explanation level</span>
              <div
                role="group"
                aria-label="Settings explanation level"
                className="segments"
              >
                <button
                  type="button"
                  aria-pressed={mode === "basic"}
                  onClick={() => setMode("basic")}
                >
                  Basic (Plain)
                </button>
                <button
                  type="button"
                  aria-pressed={mode === "advanced"}
                  onClick={() => setMode("advanced")}
                >
                  Advanced (Full)
                </button>
              </div>
            </div>
            <p className="text-[11px] text-muted">
              Basic explains concepts in plain English while retaining units,
              dates, and LOS caveats. Advanced exposes full pipeline stages,
              percentiles, and D3 gate diagnostics.
            </p>
            <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
              <span>Color theme</span>
              <Button onClick={toggleTheme}>
                {light ? <Moon size={14} /> : <Sun size={14} />}
                <span>{light ? "Switch to dark" : "Switch to light"}</span>
              </Button>
            </div>
          </div>
        </div>

        <div className="surface space-y-4 p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-ink">
            <Languages className="h-4 w-4 text-accent" />
            <h2>Ask Dhara &amp; Selection Exports</h2>
          </div>
          <div className="space-y-3 text-xs text-soft">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span>Ask Dhara language</span>
              <Segments
                label="Ask Dhara language"
                options={["en", "hi"] as const}
                value={language}
                change={setLanguage}
              />
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span>Preferred brief format</span>
              <Segments
                label="Preferred brief format"
                options={["pdf", "html", "markdown", "csv"] as const}
                value={prefs.preferredBriefFormat}
                change={updateFormat}
              />
            </div>
            <p className="text-[11px] text-muted">
              Selection Briefs embed dataset run ID, observation span
              (2021-01-03..2022-12-24), noise floor (±{meta.sigma_stable_mmyr}{" "}
              mm/yr), and LOS geometry caveat.
            </p>
          </div>
        </div>
      </section>

      {/* Saved Locations Watch-List (Dataset Version Tracking Only) */}
      <section className="surface space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <div className="flex items-center gap-2 text-sm font-semibold text-ink">
              <Bookmark className="h-4 w-4 text-accent" />
              <h2>Saved Locations Watch-List (Device Only)</h2>
            </div>
            <p className="mt-1 text-xs text-muted">
              Tracks whether saved localities match the active dataset version (
              <span className="font-mono text-soft">{meta.run_id}</span>). No
              threshold alerts or predictive risk notifications are issued.
            </p>
          </div>
          <Link href="/deformation" className="control">
            Open map to add locations
          </Link>
        </div>

        {saved.length === 0 ? (
          <div className="rounded-lg border border-ink/10 bg-canvas/50 p-4 text-xs text-muted">
            No locations saved yet. Select any Delhi NCR district, hotspot, or
            grid cell on{" "}
            <Link href="/deformation" className="text-accent underline">
              Movement map
            </Link>{" "}
            and click <strong>Save location</strong> in the Inspector panel.
          </div>
        ) : (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Area / Bookmark</th>
                  <th>Coordinates</th>
                  <th>LOS Rate (±1σ)</th>
                  <th>Dataset Check</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {saved.map((item) => {
                  const matchesActive = item.savedRunId === meta.run_id;
                  return (
                    <tr key={item.id}>
                      <td>
                        <div className="font-medium text-ink">{item.label}</div>
                        <div className="text-[11px] text-muted">
                          {item.kind} · saved {item.savedAtIso.slice(0, 10)}
                        </div>
                      </td>
                      <td className="font-mono text-xs">
                        {item.lat.toFixed(4)}° N, {item.lon.toFixed(4)}° E
                      </td>
                      <td className="font-mono text-xs">
                        {item.medianVelMmyr !== null
                          ? `${item.medianVelMmyr.toFixed(2)}${item.medianStdMmyr == null ? " mm/yr (uncertainty unavailable)" : ` ± ${item.medianStdMmyr.toFixed(2)} mm/yr`}`
                          : "Masked"}
                      </td>
                      <td>
                        <span
                          className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                            matchesActive
                              ? "bg-accent/15 text-accent"
                              : "bg-amber/15 text-amber"
                          }`}
                        >
                          {matchesActive
                            ? "Matches current B0"
                            : `Newer release vs ${item.savedRunId}`}
                        </span>
                      </td>
                      <td>
                        <div className="flex items-center gap-2">
                          <Link
                            href={`/deformation?q=${encodeURIComponent(
                              `${item.lat.toFixed(4)}, ${item.lon.toFixed(4)}`,
                            )}`}
                            className="text-xs text-accent underline"
                          >
                            Open
                          </Link>
                          <button
                            type="button"
                            aria-label={`Remove ${item.label}`}
                            onClick={() =>
                              setSaved(removeSavedLocation(item.id))
                            }
                            className="text-xs text-danger hover:underline"
                          >
                            <Trash2 className="inline h-3.5 w-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* Data Source & Fallback Status */}
      <section className="surface space-y-4 p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-ink">
            <Database className="h-4 w-4 text-accent" />
            <h2>Data Backend &amp; Offline Resilience</h2>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => void probeApiHealth()}>
              <RefreshCw size={14} />
              <span>Test API connection</span>
            </Button>
            <Button onClick={clearSavedViewBookmark}>
              <Globe2 size={14} />
              <span>Reset map share bookmark</span>
            </Button>
          </div>
        </div>
        <p className="text-xs text-soft">
          Status:{" "}
          <span
            className={`font-mono ${
              apiState.live ? "text-accent" : "text-ink"
            }`}
          >
            {apiState.detail}
          </span>
        </p>
        <p className="text-[11px] text-muted">
          When external basemaps (OSM/Sentinel-2/Terrain) or FastAPI are
          offline, verified Delhi B0 pixels, local Grid vector graticule,
          61-epoch histories, and PDF/HTML/CSV exports stay operational.
        </p>
      </section>
    </div>
  );
}
