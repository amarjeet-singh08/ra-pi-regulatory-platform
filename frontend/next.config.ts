import type { NextConfig } from "next";

const isStaticExport = process.env.NEXT_STATIC_EXPORT === "1";

const nextConfig: NextConfig = {
  ...(isStaticExport ? { output: "export", trailingSlash: true } : {}),
  images: {
    unoptimized: true,
  },
  ...(isStaticExport
    ? {}
    : {
        experimental: {
          proxyTimeout: 120_000,
        },
        async rewrites() {
          const backendUrl = process.env.RA_PI_BACKEND_URL || "http://127.0.0.1:8000";
          return [
            {
              source: "/api/:path*",
              destination: `${backendUrl}/api/:path*`,
            },
            {
              source: "/assets/:path*",
              destination: `${backendUrl}/assets/:path*`,
            },
          ];
        },
      }),
};

export default nextConfig;
