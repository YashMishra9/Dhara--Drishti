"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";

export type ReadingMode = "basic" | "advanced";

interface ModeContextValue {
  mode: ReadingMode;
  isAdvanced: boolean;
  setMode: (next: ReadingMode) => void;
  toggleMode: () => void;
}

const ModeContext = createContext<ModeContextValue>({
  mode: "basic",
  isAdvanced: false,
  setMode: () => {},
  toggleMode: () => {},
});

const STORAGE_KEY = "dhara_reading_mode";

function parseMode(val: string | null | undefined): ReadingMode | null {
  if (val === "basic" || val === "advanced") return val;
  return null;
}

export function ModeProvider({ children }: { children: ReactNode }) {
  const [mode, setModeState] = useState<ReadingMode>("basic");

  useEffect(() => {
    try {
      const params = new URLSearchParams(window.location.search);
      const fromUrl = parseMode(params.get("mode"));
      const fromStorage = parseMode(window.localStorage.getItem(STORAGE_KEY));
      const resolved = fromUrl ?? fromStorage ?? "basic";
      setModeState(resolved);
      if (fromUrl && fromUrl !== fromStorage) {
        window.localStorage.setItem(STORAGE_KEY, fromUrl);
      }
    } catch {
      // Ignore SSR/storage restrictions.
    }
  }, []);

  const setMode = useCallback((next: ReadingMode) => {
    setModeState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
      const url = new URL(window.location.href);
      url.searchParams.set("mode", next);
      // replaceState preserves MapLibre pan, zoom, and layer state without navigation reset.
      window.history.replaceState(null, "", url.toString());
    } catch {
      // Ignore URL update failures in constrained frames.
    }
  }, []);

  const toggleMode = useCallback(() => {
    setModeState((prev) => {
      const next: ReadingMode = prev === "basic" ? "advanced" : "basic";
      try {
        window.localStorage.setItem(STORAGE_KEY, next);
        const url = new URL(window.location.href);
        url.searchParams.set("mode", next);
        window.history.replaceState(null, "", url.toString());
      } catch {}
      return next;
    });
  }, []);

  return (
    <ModeContext.Provider
      value={{
        mode,
        isAdvanced: mode === "advanced",
        setMode,
        toggleMode,
      }}
    >
      {children}
    </ModeContext.Provider>
  );
}

export function useReadingMode() {
  return useContext(ModeContext);
}
