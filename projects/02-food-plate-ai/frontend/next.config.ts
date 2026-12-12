import type { NextConfig } from "next";

const apiBase = process.env.API_PROXY_TARGET || "https://food-plate-ai-api.onrender.com";

const nextConfig: NextConfig = {
  poweredByHeader: false,
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${apiBase}/api/:path*` }];
  },
};

export default nextConfig;
