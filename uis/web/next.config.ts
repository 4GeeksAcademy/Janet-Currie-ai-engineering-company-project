import type { NextConfig } from "next";
import path from "path";

import { securityHeaders } from "../security-headers";

const healthcoreSrc = path.resolve(__dirname, "../../src");

const nextConfig: NextConfig = {
  experimental: {
    externalDir: true,
  },
  turbopack: {
    resolveAlias: {
      "@healthcore": healthcoreSrc,
    },
  },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  webpack: (config) => {
    config.resolve.alias = {
      ...config.resolve.alias,
      "@healthcore": healthcoreSrc,
    };
    return config;
  },
};

export default nextConfig;
