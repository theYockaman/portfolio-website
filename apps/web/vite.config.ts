import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// The admin is served by the API at /admin/. In development Vite serves it on :5180 and proxies the API's paths
// (and the public pages' uploads) to `portfolio-api` on 127.0.0.1:8099, so the browser talks to one origin.
const API = process.env.PORTFOLIO_API_URL ?? "http://127.0.0.1:8099";

export default defineConfig({
  base: "/admin/",
  plugins: [react()],
  server: {
    port: 5180,
    proxy: { "/api": API, "/uploads": API, "/livez": API },
  },
  build: { outDir: "dist", emptyOutDir: true },
  test: {
    environment: "happy-dom",
    include: ["tests/**/*.test.{ts,tsx}"],
  },
});
