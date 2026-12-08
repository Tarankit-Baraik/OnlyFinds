import type { Metadata } from "next";
import { Instrument_Serif, Inter } from "next/font/google";
import "./globals.css";
import { Providers } from "./providers";
import { SiteFooter, SiteHeader, ThemeToggle } from "./shell";

// self-hosted at build time by next/font: no font requests at runtime
const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });
const display = Instrument_Serif({ subsets: ["latin"], weight: "400", variable: "--font-display" });

export const metadata: Metadata = {
  title: { default: "OnlyFinds", template: "%s · OnlyFinds" },
  description: "Multi-stage product recommender, offline-evaluated on Amazon Reviews 2023",
};

// applies the stored theme before first paint (Next's documented pattern); light is the default
const THEME = `(function(){try{var t=localStorage.getItem("onlyfinds.theme");if(t==="dark"||t==="light")document.documentElement.setAttribute("data-theme",t)}catch(e){}})()`;

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // suppressHydrationWarning covers only <html>'s own attributes, which the theme script may change before hydration
    <html lang="en" data-theme="light" data-scroll-behavior="smooth" suppressHydrationWarning className={`${inter.variable} ${display.variable}`}>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME }} />
      </head>
      <body className="flex min-h-dvh flex-col font-sans antialiased">
        <a href="#main" className="sr-only z-50 rounded-full bg-ink px-4 py-2 text-bg focus:not-sr-only focus:fixed focus:top-3 focus:left-3">
          Skip to content
        </a>
        <Providers>
          <SiteHeader />
          <main id="main" tabIndex={-1} className="flex-1 outline-none">{children}</main>
          <SiteFooter />
          <ThemeToggle />
        </Providers>
      </body>
    </html>
  );
}
