import type { NextConfig } from "next";
import path from "path";

import { securityHeaders } from "../security-headers";

const nextConfig: NextConfig = {
  experimental: {
    externalDir: true,
  },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
  webpack: (config) => {
    config.resolve.alias = {
      ...config.resolve.alias,
      "@healthcore": path.resolve(__dirname, "../../src"),
    };
    return config;
  },
};

export default nextConfig;
