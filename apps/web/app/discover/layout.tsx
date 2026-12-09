import type { Metadata } from "next";

export const metadata: Metadata = { title: "Discover" };

export default function Layout({ children }: LayoutProps<"/discover">) {
  return children;
}
