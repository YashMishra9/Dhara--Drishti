export interface SavedLocationRecord {
  id: string;
  label: string;
  kind: string;
  lat: number;
  lon: number;
  medianVelMmyr: number | null;
  medianStdMmyr: number | null;
  savedRunId: string;
  savedAtIso: string;
}

export interface WorkspacePreferences {
  preferredBriefFormat: "pdf" | "html" | "markdown" | "csv";
}

export const SAVED_LOCATIONS_KEY = "dhara-saved-locations-v1";
export const WORKSPACE_PREFS_KEY = "dhara-preferences-v1";

export function loadSavedLocations(): SavedLocationRecord[] {
  if (typeof window === "undefined") return [];
  try {
    const raw = window.localStorage.getItem(SAVED_LOCATIONS_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as SavedLocationRecord[]) : [];
  } catch {
    return [];
  }
}

export function saveLocationRecord(
  entry: SavedLocationRecord,
): SavedLocationRecord[] {
  const existing = loadSavedLocations().filter((item) => item.id !== entry.id);
  const next = [entry, ...existing].slice(0, 40);
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(SAVED_LOCATIONS_KEY, JSON.stringify(next));
    } catch {
      // Ignore quota errors in restricted browsing contexts
    }
  }
  return next;
}

export function removeSavedLocation(id: string): SavedLocationRecord[] {
  const next = loadSavedLocations().filter((item) => item.id !== id);
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(SAVED_LOCATIONS_KEY, JSON.stringify(next));
    } catch {
      // Ignore storage failures
    }
  }
  return next;
}

export function loadWorkspacePreferences(): WorkspacePreferences {
  if (typeof window === "undefined") {
    return { preferredBriefFormat: "pdf" };
  }
  try {
    const raw = window.localStorage.getItem(WORKSPACE_PREFS_KEY);
    if (!raw) return { preferredBriefFormat: "pdf" };
    const parsed = JSON.parse(raw) as Partial<WorkspacePreferences>;
    const fmt = parsed.preferredBriefFormat;
    if (
      fmt === "pdf" ||
      fmt === "html" ||
      fmt === "markdown" ||
      fmt === "csv"
    ) {
      return { preferredBriefFormat: fmt };
    }
  } catch {
    // Ignore parse errors
  }
  return { preferredBriefFormat: "pdf" };
}

export function saveWorkspacePreferences(prefs: WorkspacePreferences): void {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(WORKSPACE_PREFS_KEY, JSON.stringify(prefs));
  } catch {
    // Ignore storage errors
  }
}
