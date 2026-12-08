import type { Metadata } from "next";

export const metadata: Metadata = { title: "Simulation" };

export default function Layout({ children }: LayoutProps<"/simulation">) {
  return children;
}
