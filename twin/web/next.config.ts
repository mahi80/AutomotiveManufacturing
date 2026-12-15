import type { NextConfig } from "next";

// TWIN_EXPORT=1 builds a static copy served under /twin by the investigation app (one site, one sign-in).
const exporting = process.env.TWIN_EXPORT === "1";

const nextConfig: NextConfig = {
  env: { NEXT_PUBLIC_BASE: exporting ? "/twin" : "" },
  ...(exporting ? { output: "export", basePath: "/twin", images: { unoptimized: true }, trailingSlash: true } : {}),
  // Partial prerendering cannot run in a static export, so these are off for TWIN_EXPORT builds.
  cacheComponents: !exporting,
  partialPrefetching: !exporting,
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
