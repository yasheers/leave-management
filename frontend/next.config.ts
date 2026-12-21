import type { NextConfig } from "next";

// Where the Next.js server forwards /api requests. Inside Docker this is the
// backend service name. Read at build time, so it is passed as a build arg.
const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  output: "standalone",
  // The browser only ever calls /api/* on the same origin (localhost:3000).
  // Next.js proxies those calls to Django, so session and CSRF cookies are
  // same-origin and no CORS configuration is needed.
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: `${backendUrl}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
