import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";
import { DEMO } from "@/lib/api";
import { CategorySwitch } from "./components";

export const metadata: Metadata = {
  title: "OnlyFinds",
  description: "Multi-stage product recommender, offline-evaluated on Amazon Reviews 2023",
};

const NAV = [
  ["/feed", "Feed"],
  ["/preferences", "Preferences"],
  ["/evaluation", "Evaluation"],
  ["/simulation", "Simulation"],
  ["/about", "About"],
] as const;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full flex flex-col">
        <header className="border-b border-neutral-300 dark:border-neutral-700">
          <nav className="mx-auto flex max-w-6xl flex-wrap items-center gap-4 p-4" aria-label="Main">
            <Link href="/" className="font-bold">
              OnlyFinds
            </Link>
            {NAV.map(([href, label]) => (
              <Link key={href} href={href} className="hover:underline">
                {label}
              </Link>
            ))}
            {DEMO && (
              <span className="ml-auto flex items-center gap-3">
                <CategorySwitch />
                <span className="rounded bg-amber-200 px-2 py-0.5 text-sm text-amber-900">Demo: static data</span>
              </span>
            )}
          </nav>
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 p-4">{children}</main>
      </body>
    </html>
  );
}
