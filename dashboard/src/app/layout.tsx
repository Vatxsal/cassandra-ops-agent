import type { Metadata } from "next";

import "./globals.css";

import { Sidebar } from "@/components/Sidebar";
import { ToastProvider } from "@/components/ToastProvider";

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
      <body className="min-h-screen font-sans antialiased">
        <ToastProvider>
          <Sidebar />
          <div className="lg:pl-64">
            <main className="mx-auto w-full max-w-[1320px] px-4 pb-16 pt-6 sm:px-6 lg:px-10 lg:pt-10">
              {children}
            </main>
          </div>
        </ToastProvider>
      </body>
    </html>
  );
}
