import type { Metadata } from "next";

export const metadata: Metadata = { title: "Preferences" };

export default function Layout({ children }: LayoutProps<"/preferences">) {
  return children;
}
