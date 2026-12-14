"use client";

import { useState, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import { TopNav } from "./topnav";
import { cn } from "@/lib/utils";
import { ModeProvider } from "@/lib/mode-context";
import { ChatContextProvider } from "@/lib/chat/chat-context";
import { AskDharaWidget } from "@/components/chat/ask-dhara-widget";

export function AppShell({ children }: { children: ReactNode }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const pathname = usePathname();
  const isMapFull = pathname === "/deformation";

  return (
    <ModeProvider>
      <ChatContextProvider>
        <div className="flex min-h-screen flex-col overflow-x-clip bg-[#121311] bg-radar-grid text-[#f6f6f2]">
          <TopNav
            mobileOpen={mobileOpen}
            onToggleMobile={() => setMobileOpen((v) => !v)}
            onCloseMobile={() => setMobileOpen(false)}
          />
          <main
            className={cn(
              "flex-1 w-full",
              isMapFull ? "p-0" : "mx-auto max-w-[1440px] px-5 pt-8 pb-24 lg:px-10 lg:pt-12 lg:pb-24"
            )}
          >
            {children}
          </main>
          <AskDharaWidget />
        </div>
      </ChatContextProvider>
    </ModeProvider>
  );
}
