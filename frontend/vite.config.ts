import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";

// The FastAPI backend runs on :8000 in development; Vite forwards /api to it so cookies stay same-origin.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    warmup: { clientFiles: ["./src/main.tsx", "./src/pages/*.tsx"] },
    proxy: { "/api": { target: "http://127.0.0.1:8000", changeOrigin: false } },
  },
  // Pre-bundled up front, so opening a chart page never triggers a mid-session reload in development.
  optimizeDeps: { include: ["react", "react-dom/client", "react-router-dom", "@tanstack/react-query", "recharts"] },
  test: { environment: "jsdom", setupFiles: ["./src/test/setup.ts"], css: false },
  css: { modules: { localsConvention: "camelCaseOnly" } },
});
