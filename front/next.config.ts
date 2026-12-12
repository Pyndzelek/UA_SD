import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // small self-contained server for the docker image (node server.js)
  output: "standalone",
  // don't let next dev write AGENTS.md into the repo
  agentRules: false,
  experimental: {
    agentUpgrade: false,
  },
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
