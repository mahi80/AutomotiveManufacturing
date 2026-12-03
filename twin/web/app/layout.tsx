import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "Virtual plant twin",
  description: "Simulated fastener, moulding and tablet plants with quality views and an AI investigation replay.",
};

export const viewport: Viewport = { themeColor: "#0a0f14" };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="h-full">{children}</body>
    </html>
  );
}
