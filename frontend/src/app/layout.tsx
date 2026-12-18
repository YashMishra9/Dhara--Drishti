import type { Metadata } from "next";
import "@fontsource-variable/inter/index.css";
import "maplibre-gl/dist/maplibre-gl.css";
import "./globals.css";
import { AppShell } from "@/components/layout/app-shell";

export const metadata: Metadata = {
  title: "Dhara-Drishti — Satellite Land Subsidence Monitor",
  description:
    "Affordable satellite-based ground movement tracking for Indian cities using Sentinel-1 InSAR on standard laptop CPUs (EYICPS#50).",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <script
          dangerouslySetInnerHTML={{
            __html:
              "try{document.documentElement.dataset.theme=localStorage.getItem('dhara-theme')==='light'?'light':'dark'}catch{}",
          }}
        />
      </head>
      <body className="min-h-screen bg-canvas text-ink antialiased">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
