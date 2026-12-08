import type { Metadata } from "next";

export const metadata: Metadata = { title: "Evaluation" };

export default function Layout({ children }: LayoutProps<"/evaluation">) {
  return children;
}
