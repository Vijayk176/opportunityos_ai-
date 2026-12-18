import type { NextConfig } from "next";

/** Sent with every page. (A strict Content-Security-Policy is not set: see docs/12 for why.) */
const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" }, // the app cannot be framed by another site (clickjacking)
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" }, // other sites never see full URLs
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
];

const nextConfig: NextConfig = {
  poweredByHeader: false, // do not advertise the framework
  // Docker sets NEXT_OUTPUT=standalone: a self-contained server.js with only the files it needs (small image).
  // Locally it stays unset, so `npm run dev` and `npm start` work as before.
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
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
};

export default nextConfig;
