"use client";
import {
  createContext,
  useContext,
  useState,
  useEffect,
  type ReactNode,
} from "react";
import { usePathname } from "next/navigation";
import { TopNav } from "./topnav";
import { ModeProvider } from "@/lib/mode-context";
import { ChatContextProvider } from "@/lib/chat/chat-context";
import { AskDharaWidget } from "@/components/chat/ask-dhara-widget";
import type { CityProfile } from "@/lib/data/types";
type City = CityProfile["cityId"];
const Workspace = createContext<{
  city: City;
  setCity: (v: City) => void;
  light: boolean;
  toggleTheme: () => void;
} | null>(null);
export function useWorkspace() {
  return useContext(Workspace)!;
}
export function AppShell({ children }: { children: ReactNode }) {
  const path = usePathname();
  const [folded, fold] = useState(false);
  const [city, setCity] = useState<City>("delhi_ncr");
  const [light, setLight] = useState(false);
  useEffect(() => {
    setLight(document.documentElement.dataset.theme === "light");
    try {
      fold(localStorage.getItem("dhara-rail") === "closed");
    } catch {}
  }, []);
  function toggleTheme() {
    const value = light ? "dark" : "light";
    document.documentElement.dataset.theme = value;
    setLight(!light);
    try {
      localStorage.setItem("dhara-theme", value);
    } catch {}
  }
  function toggle() {
    fold(!folded);
    try {
      localStorage.setItem("dhara-rail", folded ? "open" : "closed");
    } catch {}
  }
  return (
    <Workspace.Provider value={{ city, setCity, light, toggleTheme }}>
      <ModeProvider>
        <ChatContextProvider city={city}>
          <div
            className={
              path === "/" ? "public" : folded ? "desk folded" : "desk"
            }
          >
            <a href="#main" className="skip">
              Skip to content
            </a>
            <TopNav folded={folded} toggle={toggle} />
            <main
              id="main"
              className={
                path === "/"
                  ? ""
                  : path === "/deformation"
                    ? "map-page"
                    : "content"
              }
            >
              {children}
            </main>
            <AskDharaWidget />
          </div>
        </ChatContextProvider>
      </ModeProvider>
    </Workspace.Provider>
  );
}
