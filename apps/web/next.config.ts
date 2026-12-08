import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  // keep old links working: the feed page became Discover; About merged into Home and the knowledge base
  redirects: async () => [
    { source: "/feed", destination: "/discover", permanent: true },
    { source: "/about", destination: "/", permanent: true },
  ],
};

export default nextConfig;
