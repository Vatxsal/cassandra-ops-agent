import type { Metadata } from "next";

import "./globals.css";

import { ToastProvider } from "@/components/ToastProvider";
import { TopBar } from "@/components/TopBar";

export const metadata: Metadata = {
  title: "Ops Agent",
  description: "Agentic server operations dashboard",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body className="min-h-screen bg-slate-950 text-slate-100 antialiased">
        <ToastProvider>
          <TopBar />
          <main className="mx-auto w-full max-w-7xl px-4 py-6">{children}</main>
        </ToastProvider>
      </body>
    </html>
  );
}
