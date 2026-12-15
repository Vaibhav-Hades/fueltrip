import type { NextConfig } from "next";

// Static export so the same bundle runs on any static host AND inside the Capacitor Android WebView.
// No server-side Next.js features are used (see docs/FuelTrip-Architecture-Proposal.md §2.1).
// cacheComponents / partialPrefetching are not supported with output: "export" in Next.js 16.
const nextConfig: NextConfig = {
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
  reactStrictMode: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
